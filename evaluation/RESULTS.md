# Claim evaluation (holdout.json)

Each claim is checked separately against its full policy. Zero or multiple verdicts count as one split error. Undefined scores are zero.

| Checker | Correct | Accuracy | Macro F1 |
|---|---:|---:|---:|
| JS baseline | 29/45 | 64.4% | 64.0% |
| Hybrid | 36/45 | 80.0% | 80.6% |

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
| supported | 100.0% | 73.3% | 84.6% |
| contradicted | 91.7% | 73.3% | 81.5% |
| unsupported | 63.6% | 93.3% | 75.7% |

Confusion matrix with expected labels in rows and predictions in columns.

| Expected | supported | contradicted | unsupported | split error |
|---|---:|---:|---:|---:|
| supported | 11 | 0 | 4 | 0 |
| contradicted | 0 | 11 | 4 | 0 |
| unsupported | 0 | 1 | 14 | 0 |

### Incorrect claims

Claim numbers start at 1 within each policy.

| Policy and claim | Expected | Predicted |
|---|---|---|
| `station-luggage#2` | supported | unsupported |
| `thermostat-warranty#4` | supported | unsupported |
| `thermostat-warranty#5` | contradicted | unsupported |
| `dog-grooming#2` | contradicted | unsupported |
| `water-bills#3` | supported | unsupported |
| `shared-folders#3` | unsupported | contradicted |
| `shared-folders#5` | supported | unsupported |
| `community-garden#2` | contradicted | unsupported |
| `home-cleaning#1` | contradicted | unsupported |
