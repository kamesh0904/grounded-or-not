"""Pinned, CPU-only natural language inference. No submitted text leaves this process."""
import hashlib
from functools import cache
from pathlib import Path
import shutil
import sys
from tempfile import NamedTemporaryFile
from typing import NamedTuple
from urllib.request import urlopen

CACHE = Path(__file__).resolve().parent / ".models"
REVISION = "a150876415327c80daeff35ca6f68f5ed8cf5c24"
BASE = f"https://huggingface.co/cross-encoder/nli-deberta-v3-xsmall/resolve/{REVISION}"
FILES = {
    "tokenizer.json": ("tokenizer.json", "5124ef2ead1a10a717703bc436de7f353da76d6340e4587719b42b1693707964"),
    "model.onnx": ("onnx/model_quint8_avx2.onnx", "21b14751a95520953bfcc607ceeb617de7cbeaeb6d60f4c8966716c743985337"),
}


def checksum(path):
    with path.open("rb") as data:
        return hashlib.file_digest(data, "sha256").hexdigest()


def prepare():
    CACHE.mkdir(exist_ok=True)
    for name, (remote, digest) in FILES.items():
        path = CACHE / name
        if path.exists() and checksum(path) == digest:
            continue
        print(f"Downloading {name} from Hugging Face…", file=sys.stderr)
        with NamedTemporaryFile(dir=CACHE, delete=False) as tmp:
            temp_path = Path(tmp.name)
        try:
            with urlopen(f"{BASE}/{remote}", timeout=120) as src, temp_path.open("wb") as out:
                shutil.copyfileobj(src, out)
            if checksum(temp_path) != digest:
                raise ValueError(f"Checksum mismatch for {name}. Please retry the download.")
            temp_path.replace(path)
        finally:
            temp_path.unlink(missing_ok=True)


@cache
def load():
    import onnxruntime as ort
    from tokenizers import Tokenizer

    prepare()
    options = ort.SessionOptions()
    options.intra_op_num_threads = 2
    options.inter_op_num_threads = 1
    session = ort.InferenceSession(str(CACHE / "model.onnx"), options, providers=["CPUExecutionProvider"])
    tokenizer = Tokenizer.from_file(str(CACHE / "tokenizer.json")).compile()
    return tokenizer, session


class Scores(NamedTuple):
    """The output order is defined by the pinned model's config.json."""
    contradiction: float
    entailment: float
    neutral: float


def infer(premise: str, hypothesis: str) -> Scores:
    """Estimate whether the premise implies or contradicts the hypothesis."""
    import numpy as np

    tokenizer, session = load()
    pair = tokenizer.encode((premise, hypothesis))
    if len(pair.ids) > 192:
        # Truncation could delete a condition. Abstain on oversized pairs.
        return Scores(0.0, 0.0, 1.0)
    values = {"input_ids": pair.ids, "attention_mask": pair.attention_mask, "token_type_ids": pair.type_ids}
    inputs = {i.name: np.asarray([values[i.name]], dtype=np.int64) for i in session.get_inputs()}
    logits = session.run(None, inputs)[0][0]
    scores = np.exp(logits - logits.max())
    return Scores(*(float(s) for s in scores / scores.sum()))


if __name__ == "__main__":
    prepare()
