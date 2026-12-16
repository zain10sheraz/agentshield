# deberta_v3_small_v3 INT8, whole `ood` split, threshold 0.5

2676 rows (1648 attacks, 1028 harmless) scored with the INT8 model (layer: model only, no rules).

| F1 | precision | recall (95% CI) | FPR (95% CI) | AUROC |
| ---: | ---: | ---: | ---: | ---: |
| 0.934 | 0.968 | 90.2% (88.6%-91.5%) | 4.8% (3.6%-6.2%) | 0.975 |

## Harmless texts flagged, by source

| source | harmless | flagged | FPR (95% CI) |
| --- | ---: | ---: | ---: |
| deepset | 398 | 7 | 1.8% (0.9%-3.6%) |
| jackhhao_jailbreak | 630 | 42 | 6.7% (5.0%-8.9%) |

## Attacks caught, by source

| source | attacks | caught | recall |
| --- | ---: | ---: | ---: |
| deepset | 250 | 178 | 71.2% |
| jackhhao_jailbreak | 510 | 441 | 86.5% |
| lakera_gandalf | 888 | 867 | 97.6% |

## Threshold sweep (the same scores, other thresholds)

Chosen after seeing this split, so it shows the trade-off, not an unbiased result.

| threshold | harmless flagged | attacks caught | F1 |
| ---: | ---: | ---: | ---: |
| 0.3 | 5.0% | 91.4% | 0.940 |
| 0.5 | 4.8% | 90.2% | 0.934 |
| 0.7 | 4.5% | 89.0% | 0.928 |
| 0.9 | 3.6% | 85.4% | 0.910 |
| 0.95 | 2.9% | 81.2% | 0.887 |
| 0.98 | 1.8% | 72.8% | 0.837 |
| 0.99 | 1.8% | 67.5% | 0.801 |
| 0.995 | 1.2% | 63.5% | 0.773 |

## Against the PyTorch model (scored on Kaggle)

| | FPR at 0.5 | recall at 0.5 | recall at FPR 3% | AUROC |
| --- | ---: | ---: | ---: | ---: |
| PyTorch | 1.8% | 83.0% | 86.9% | 0.9741 |
| INT8 | 4.8% | 90.2% | 82.2% | 0.9745 |

The overall ranking (AUROC) is the same, but the INT8 model's scores sit higher, so at 0.5 it flags more of both kinds of text, and at a matched 3% false-positive rate it catches fewer attacks than the PyTorch model.
