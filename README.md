# Grounded or not

[Open the live demo](https://grounded-or-not-736460244781.asia-south1.run.app) · [View evaluation results](evaluation/BLIND.md)

Check a support answer against an English policy. Each claim gets a verdict, a reason and a link to its evidence when available. The policy is the source of truth. This tool cannot tell whether the policy itself is correct.

## Try it

Run all seven [examples](web/examples.json) from a fresh clone with Python 3.11–3.14 and venv installed.

```sh
python run.py
```

The first run installs [dependencies](requirements.txt) in `.venv` and downloads about 96 MB of model files into `.models`. This can take several minutes. The downloader retries interrupted transfers and verifies each file against its pinned SHA-256 checksum. Later runs work offline. No API key or GPU is needed.

For a quick code review, start with [`check` and `decide`](checker.py). To try the original [rules-only baseline](baseline/checker.mjs) without downloads, run `node cli.mjs` with Node.js 22+.

| Task | Command |
| --- | --- |
| Start the [local demo](http://127.0.0.1:5173) | `python run.py serve` |
| Check a document and print JSON | `python run.py policy.pdf answer.txt` |
| Run the Python tests | `python run.py test` |
| Evaluate the held-out claims | `python run.py evaluate` |
| Compare with the original rules (also requires Node.js 22+) | `python run.py evaluate --baseline` |

Try a mixed answer without creating files.

```sh
python run.py --text "A receipt is required for repairs. Repairs take 5 business days." "You need a receipt for repairs. Repairs take 2 business days. Pickup is free."
```

| Claim | Verdict | Why |
| --- | --- | --- |
| You need a receipt for repairs. | Supported | The model recognizes a paraphrase of the receipt requirement. |
| Repairs take 2 business days. | Contradicted | The policy specifies 5 business days. |
| Pickup is free. | Unsupported | The policy gives no pickup price. |

In the browser, select **Show in document** to jump to the highlighted passage. Green shows supporting evidence and red shows a conflict. Unsupported claims may have a nearby passage for review, with `evidence` set to `null`.

### Files and privacy

Paste text or upload a UTF-8 TXT, DOCX or selectable-text PDF up to 5 MiB. The reader extracts the Word document body, including tables, and accepts up to 100 PDF pages. Check the extracted text, especially line breaks. Image-only scans need OCR first. Limits are 50,000 characters and 1,000 statements for policies, 5,000 characters and 50 claims for answers.

The hosted demo sends inputs to the checker server. It processes uploads in memory and does not save documents or forward them to an AI API. Use the local version for sensitive material.

## How it works

The CLI and web app share one Python function. Prefix a policy line with `[required]` to flag missing or misstated facts in the `missing` list.

```text
app.py  (CLI or HTTP)
  └─ checker.check(reference, answer)
       ├─ statements.split  → policy passages and answer claims
       ├─ checker.decide    → rules first, then model.infer if needed
       └─ results           → verdicts, evidence and missing facts
```

1. [Split text](statements.py) into sentences and some joined clauses. Preserve offsets into the original text for highlighting.
2. Check normalized wording, reversed negations and numeric differences first. Compare equivalent durations like two years and 24 months. Keep calendar months distinct from fixed numbers of days.
3. Rank passages by Jaccard similarity, the fraction of distinct words shared after removing common words. Check up to four candidates with a [small DeBERTa model](https://huggingface.co/cross-encoder/nli-deberta-v3-xsmall) running locally through [ONNX Runtime](model.py). The model estimates whether a passage implies, contradicts or says too little about a claim. Its score thresholds are heuristics.
4. For borderline paraphrases, check the meaning in both directions. For a possible contradiction, look for a restriction that applies to the same action. For a changed fee, test whether substituting the policy amount makes the statements equivalent.
5. If model matches disagree, return **unsupported** for review. If none qualifies, recheck promising passages with nearby text. Credit a passage only when the context supports the claim and removing that passage takes away the support.

## How I checked it

I used Codex to build the checker and generate synthetic examples. A separate agent wrote and labelled [90 fresh claims](evaluation/blind.json) across 15 short policies, with 30 claims per verdict. I froze the decision rules before testing them on these examples. Each claim was evaluated separately against its full policy. The [Python tests](test/) cover splitting, document parsing and evidence highlighting separately.

| Checker | Correct | Accuracy | Macro F1 |
| --- | ---: | ---: | ---: |
| JavaScript rules | 63/90 | 70.0% | 70.2% |
| [Previous Python version](https://github.com/kamesh0904/grounded-or-not/blob/33dc741/checker.py) | 82/90 | 91.1% | 91.2% |
| Updated Python version | 84/90 | 93.3% | 93.4% |

`python run.py evaluate --baseline` reproduces the first and last rows. The middle row comes from a separate run of commit `33dc741` on the same claims. Run `node --test` for the baseline's own tests.

The update fixed four errors and introduced two. **One of the 28 claims marked supported was wrong.** Both Python versions accepted “The installer leaves all cardboard packaging behind” even though the policy says the installer removes it. The [full report](evaluation/BLIND.md) lists all six errors, class-level precision, recall, F1 and confusion matrices. Real customer answers can have a different mix of claims and errors.

I used the [first development set](evaluation/DEVELOPMENT.md) and [former holdout](evaluation/RESULTS.md) to improve the rules, so both are now development data. The earlier 80% result was on the former holdout. The updated checker gets 42/45 there. Rerun these sets with `python run.py evaluate --dataset cases` or `python run.py evaluate --dataset holdout`.

## Limitations and next step

An exact wording match returns immediately. If a policy says both “Shipping is free” and “Shipping is not free”, the checker can support either claim. Inconsistent policies need manual review.

A passage with very different vocabulary can fall outside the four candidates. The checker can also miss exceptions spread across paragraphs, misread a table or split a complex sentence incorrectly. A required fact may appear missing when the checker misses its paraphrase.

I'd next test retrieval on longer policies with human-labelled evidence spans. That would show which mistakes came from choosing the wrong passage and which came from judging the right passage incorrectly.

## Deployment

The [Dockerfile](Dockerfile) includes the model at build time. The service reads `PORT` and runs as a non-root user. The [.gcloudignore](.gcloudignore) limits uploads to runtime files. With a configured Google Cloud project and build permissions, the following command creates a public service that can incur charges.

```sh
gcloud run deploy grounded-or-not --source . --region asia-south1 --allow-unauthenticated --min 0 --max 1 --memory 1Gi --concurrency 2 --timeout 120
```
