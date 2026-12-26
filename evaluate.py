"""Print a Markdown evaluation report. Pass --baseline to include the JS checker."""
import argparse
from collections import Counter
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parent
LABELS = ("supported", "contradicted", "unsupported")
COLUMNS = (*LABELS, "split error")


def load_cases(dataset):
    policies = json.loads((ROOT / f"evaluation/{dataset}.json").read_text(encoding="utf-8"))
    return [
        (f"{p['id']}#{i}", p["reference"], claim["text"], claim["expected"])
        for p in policies for i, claim in enumerate(p["claims"], 1)
    ]


def baseline(cases):
    script = """
        import { readFileSync } from 'node:fs';
        import { check } from './baseline/checker.mjs';
        const inputs = JSON.parse(readFileSync(0, 'utf8'));
        const outputs = inputs.map(([ref, text]) => check(ref, text).results.map(r => r.verdict));
        console.log(JSON.stringify(outputs));
    """
    inputs = [(ref, text) for _, ref, text, _ in cases]
    result = subprocess.run(
        ["node", "--input-type=module", "-e", script], cwd=ROOT, check=True,
        input=json.dumps(inputs), stdout=subprocess.PIPE, encoding="utf-8",
    )
    return json.loads(result.stdout)


def score(cases, outputs):
    counts = Counter()
    mistakes = []
    for (key, _, _, expected), verdicts in zip(cases, outputs, strict=True):
        if expected not in LABELS or any(v not in LABELS for v in verdicts):
            raise ValueError(f"Unknown label for {key}")
        predicted = verdicts[0] if len(verdicts) == 1 else "split error"
        counts[expected, predicted] += 1
        if predicted != expected:
            mistakes.append((key, expected, predicted))
    metrics = {}
    for label in LABELS:
        correct = counts[label, label]
        predicted = sum(counts[row, label] for row in LABELS)
        actual = sum(counts[label, col] for col in COLUMNS)
        precision = correct / predicted if predicted else 0
        recall = correct / actual if actual else 0
        f1 = 2 * correct / (predicted + actual) if predicted + actual else 0
        metrics[label] = (precision, recall, f1)
    return counts, metrics, mistakes


def report(cases, systems, dataset):
    scores = {name: score(cases, outputs) for name, outputs in systems.items()}
    print(f"# Claim evaluation ({dataset}.json)\n")
    print("Each claim is checked separately against its full policy. Zero or multiple verdicts count as one split error. Undefined scores are zero.\n")
    print("| Checker | Correct | Accuracy | Macro F1 |\n|---|---:|---:|---:|")
    for name, (_, metrics, mistakes) in scores.items():
        correct = len(cases) - len(mistakes)
        macro = sum(f1 for _, _, f1 in metrics.values()) / len(LABELS)
        print(f"| {name} | {correct}/{len(cases)} | {correct / len(cases):.1%} | {macro:.1%} |")
    for name, (counts, metrics, mistakes) in scores.items():
        print(f"\n## {name}\n")
        print("| Class | Precision | Recall | F1 |\n|---|---:|---:|---:|")
        for label, (precision, recall, f1) in metrics.items():
            print(f"| {label} | {precision:.1%} | {recall:.1%} | {f1:.1%} |")
        print("\nConfusion matrix with expected labels in rows and predictions in columns.\n")
        print("| Expected | " + " | ".join(COLUMNS) + " |\n|---|---:|---:|---:|---:|")
        for label in LABELS:
            print(f"| {label} | " + " | ".join(str(counts[label, col]) for col in COLUMNS) + " |")
        if name == "Hybrid" and mistakes:
            print("\n### Incorrect claims\n\nClaim numbers start at 1 within each policy.\n")
            print("| Policy and claim | Expected | Predicted |\n|---|---|---|")
            for key, expected, predicted in mistakes:
                print(f"| `{key}` | {expected} | {predicted} |")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", action="store_true", help="Also evaluate the JS checker using Node.js")
    parser.add_argument("--dataset", choices=["cases", "holdout", "blind"], default="blind")
    args = parser.parse_args()
    cases = load_cases(args.dataset)
    systems = {"JS baseline": baseline(cases)} if args.baseline else {}
    from checker import check

    systems["Hybrid"] = [
        [r["verdict"] for r in check(ref, text)["results"]] for _, ref, text, _ in cases
    ]
    report(cases, systems, args.dataset)
