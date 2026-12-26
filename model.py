"""Pinned, CPU-only natural language inference. No submitted text leaves this process."""
import hashlib
from functools import cache
from http.client import IncompleteRead
from pathlib import Path
import sys
from tempfile import NamedTemporaryFile
from typing import NamedTuple
from urllib.error import URLError
from urllib.request import Request, urlopen

CACHE = Path(__file__).resolve().parent / ".models"
REVISION = "a150876415327c80daeff35ca6f68f5ed8cf5c24"
BASE = f"https://huggingface.co/cross-encoder/nli-deberta-v3-xsmall/resolve/{REVISION}"
FILES = {
    "tokenizer.json": ("tokenizer.json", 8_656_624,
                       "5124ef2ead1a10a717703bc436de7f353da76d6340e4587719b42b1693707964"),
    "model.onnx": ("onnx/model_quint8_avx2.onnx", 87_377_068,
                   "21b14751a95520953bfcc607ceeb617de7cbeaeb6d60f4c8966716c743985337"),
}


def checksum(path):
    with path.open("rb") as data:
        return hashlib.file_digest(data, "sha256").hexdigest()


def download(remote, path, size, digest):
    """Resume a short transfer. Only a verified file may enter the model cache."""
    for attempt in range(3):
        offset = path.stat().st_size
        # A complete but corrupt file must be replaced from the beginning.
        resume = 0 < offset < size
        headers = {"Range": f"bytes={offset}-"} if resume else {}
        request = Request(f"{BASE}/{remote}?download=true", headers=headers)
        if attempt:
            print(f"Retrying {remote} (attempt {attempt + 1}/3)", file=sys.stderr)
        try:
            with urlopen(request, timeout=120) as response:
                # Some servers ignore Range and send the whole file again.
                append = resume and response.status == 206
                with path.open("ab" if append else "wb") as out:
                    while block := response.read(1024 * 1024):
                        out.write(block)
                        if sys.stderr.isatty():
                            print(f"\r{out.tell() / size:.0%} downloaded", end="", file=sys.stderr, flush=True)
        except (URLError, TimeoutError, ConnectionError, IncompleteRead):
            if attempt == 2:
                raise
            continue
        if sys.stderr.isatty():
            print(file=sys.stderr)
        if path.stat().st_size == size and checksum(path) == digest:
            return
    raise ValueError(f"Could not verify {remote} after three downloads. Please retry.")


def prepare():
    CACHE.mkdir(exist_ok=True)
    for name, (remote, size, digest) in FILES.items():
        path = CACHE / name
        if path.exists() and checksum(path) == digest:
            continue
        print(f"Downloading {name} from Hugging Face…", file=sys.stderr)
        with NamedTemporaryFile(dir=CACHE, delete=False) as tmp:
            temp_path = Path(tmp.name)
        try:
            download(remote, temp_path, size, digest)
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
