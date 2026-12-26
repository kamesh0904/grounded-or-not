# Claim evaluation (holdout.json)

Each claim is checked separately against its full policy. Zero or multiple verdicts count as one split error. Undefined scores are zero.

| Checker | Correct | Accuracy | Macro F1 |
|---|---:|---:|---:|
| JS baseline | 29/45 | 64.4% | 64.0% |
| Hybrid | 42/45 | 93.3% | 93.4% |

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
| supported | 100.0% | 86.7% | 92.9% |
| contradicted | 100.0% | 93.3% | 96.6% |
| unsupported | 83.3% | 100.0% | 90.9% |

Confusion matrix with expected labels in rows and predictions in columns.

| Expected | supported | contradicted | unsupported | split error |
|---|---:|---:|---:|---:|
| supported | 13 | 0 | 2 | 0 |
| contradicted | 0 | 14 | 1 | 0 |
| unsupported | 0 | 0 | 15 | 0 |

### Incorrect claims

Claim numbers start at 1 within each policy.

| Policy and claim | Expected | Predicted |
|---|---|---|
| `thermostat-warranty#5` | contradicted | unsupported |
| `water-bills#3` | supported | unsupported |
| `shared-folders#5` | supported | unsupported |
