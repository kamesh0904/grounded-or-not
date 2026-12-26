# Grounded or not

[Open the live demo](https://grounded-or-not-736460244781.asia-south1.run.app) · [View evaluation results](evaluation/RESULTS.md)

Check a support answer against an English policy. Each claim gets a verdict, a reason and a link to its evidence when available. The policy is the source of truth. This tool cannot tell whether the policy itself is correct.

## Try it

Run all seven [examples](web/examples.json) from a fresh clone with Python 3.11–3.14 and venv installed.

```sh
python run.py
```

The first run installs [dependencies](requirements.txt) in `.venv` and downloads about 96 MB of model files into `.models`. This can take several minutes. Later runs work offline. No API key or GPU is needed.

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

The CLI and web app both call [`check(reference, answer)`](checker.py). Prefix a policy line with `[required]` to flag missing or misstated facts in the `missing` list.

1. Split text into sentences and some joined clauses. Preserve offsets into the original text for highlighting.
2. Check normalized wording, reversed negations and numeric differences first. Keep different units, conditions and limits under review.
3. Rank passages by shared words and check up to four candidates with a [small DeBERTa model](https://huggingface.co/cross-encoder/nli-deberta-v3-xsmall) running locally through [ONNX Runtime](model.py). The model estimates whether a passage implies, contradicts or says too little about a claim.
4. Require a high model score for support (0.90) or contradiction (0.95), with extra checks for topic overlap and restrictions. These thresholds are heuristics. If the evidence is weak or model verdicts disagree, return **unsupported** for review.

The original JavaScript version remains available with `node cli.mjs` and `node --test`. It runs without downloads and serves as the comparison baseline.

## How I checked it

I used Codex to build the checker, write synthetic policies and run tests. The [Python tests](test/) cover document parsing, highlights, paraphrases, changed amounts, omitted restrictions and mixed claims. The evaluation uses individual claims, so it measures classification separately from splitting a long answer.

In the [development set](evaluation/cases.json), the first model pass got 36 of 45 claims right. It sometimes treated an unmentioned option as forbidden. For example, including a locker in a day pass says nothing about parking. I added a check for explicit restrictions before accepting a model-predicted contradiction. That raised the [development result](evaluation/DEVELOPMENT.md) to 42 of 45.

I then tested the final checker on a [separate set](evaluation/holdout.json) of 45 claims from nine different policies. Each verdict appears 15 times. Codex generated these examples and labels separately from the implementation. The scores describe this small synthetic sample. Real customer answers can have a different mix of claims and errors.

| Checker | Correct | Accuracy | Macro F1 |
| --- | ---: | ---: | ---: |
| Original JavaScript rules | 29/45 | 64.4% | 64.0% |
| Python rules and model | 36/45 | 80.0% | 80.6% |

The checker marked 11 claims supported. All 11 matched the labels, and it missed four valid claims. For example, it missed a paraphrase about needing supervisor approval to reclaim a suitcase without a tag. The [full report](evaluation/RESULTS.md) lists all nine errors, class-level precision, recall, F1 and confusion matrices. Run `python run.py evaluate --baseline --dataset cases` to reproduce the development comparison.

## Limitations and next step

A passage with very different vocabulary can fall outside the four candidates. The checker can also miss exceptions spread across paragraphs, misread a table or split a complex sentence incorrectly. A required fact may appear missing when the checker misses its paraphrase.

I'd next test retrieval on longer policies with human-labelled evidence spans. That would show which mistakes came from choosing the wrong passage and which came from judging the right passage incorrectly.

## Deployment

The [Dockerfile](Dockerfile) includes the model at build time. The service reads `PORT` and runs as a non-root user. The [.gcloudignore](.gcloudignore) limits uploads to runtime files. With a configured Google Cloud project and build permissions, the following command creates a public service that can incur charges.

```sh
gcloud run deploy grounded-or-not --source . --region asia-south1 --allow-unauthenticated --min 0 --max 1 --memory 1Gi --concurrency 2 --timeout 120
```
