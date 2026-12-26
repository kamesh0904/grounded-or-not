# Claim evaluation (blind.json)

Each claim is checked separately against its full policy. Zero or multiple verdicts count as one split error. Undefined scores are zero.

| Checker | Correct | Accuracy | Macro F1 |
|---|---:|---:|---:|
| JS baseline | 63/90 | 70.0% | 70.2% |
| Hybrid | 84/90 | 93.3% | 93.4% |

## JS baseline

| Class | Precision | Recall | F1 |
|---|---:|---:|---:|
| supported | 100.0% | 50.0% | 66.7% |
| contradicted | 100.0% | 60.0% | 75.0% |
| unsupported | 52.6% | 100.0% | 69.0% |

Confusion matrix with expected labels in rows and predictions in columns.

| Expected | supported | contradicted | unsupported | split error |
|---|---:|---:|---:|---:|
| supported | 15 | 0 | 15 | 0 |
| contradicted | 0 | 18 | 12 | 0 |
| unsupported | 0 | 0 | 30 | 0 |

## Hybrid

| Class | Precision | Recall | F1 |
|---|---:|---:|---:|
| supported | 96.4% | 90.0% | 93.1% |
| contradicted | 96.6% | 93.3% | 94.9% |
| unsupported | 87.9% | 96.7% | 92.1% |

Confusion matrix with expected labels in rows and predictions in columns.

| Expected | supported | contradicted | unsupported | split error |
|---|---:|---:|---:|---:|
| supported | 27 | 0 | 3 | 0 |
| contradicted | 1 | 28 | 1 | 0 |
| unsupported | 0 | 1 | 29 | 0 |

### Incorrect claims

Claim numbers start at 1 within each policy.

| Policy and claim | Expected | Predicted |
|---|---|---|
| `theatre-tickets#6` | contradicted | unsupported |
| `clothing-alterations#3` | supported | unsupported |
| `produce-box#2` | unsupported | contradicted |
| `furniture-assembly#5` | contradicted | supported |
| `resident-parking#6` | supported | unsupported |
| `cake-orders#4` | supported | unsupported |
