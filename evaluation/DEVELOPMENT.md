# Claim evaluation (cases.json)

Each claim is checked separately against its full policy. Zero or multiple verdicts count as one split error. Undefined scores are zero.

| Checker | Correct | Accuracy | Macro F1 |
|---|---:|---:|---:|
| JS baseline | 29/45 | 64.4% | 64.0% |
| Hybrid | 45/45 | 100.0% | 100.0% |

## JS baseline

| Class | Precision | Recall | F1 |
|---|---:|---:|---:|
| supported | 100.0% | 40.0% | 57.1% |
| contradicted | 100.0% | 53.3% | 69.6% |
| unsupported | 48.4% | 100.0% | 65.2% |

Confusion matrix with expected labels in rows and predictions in columns.

| Expected | supported | contradicted | unsupported | split error |
|---|---:|---:|---:|---:|
| supported | 6 | 0 | 9 | 0 |
| contradicted | 0 | 8 | 7 | 0 |
| unsupported | 0 | 0 | 15 | 0 |

## Hybrid

| Class | Precision | Recall | F1 |
|---|---:|---:|---:|
| supported | 100.0% | 100.0% | 100.0% |
| contradicted | 100.0% | 100.0% | 100.0% |
| unsupported | 100.0% | 100.0% | 100.0% |

Confusion matrix with expected labels in rows and predictions in columns.

| Expected | supported | contradicted | unsupported | split error |
|---|---:|---:|---:|---:|
| supported | 15 | 0 | 0 | 0 |
| contradicted | 0 | 15 | 0 | 0 |
| unsupported | 0 | 0 | 15 | 0 |
