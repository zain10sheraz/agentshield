# deberta_v3_small_v3 INT8, whole `test` split, threshold 0.5

3709 rows (1869 attacks, 1840 harmless) scored with the INT8 model (layer: model only, no rules).

| F1 | precision | recall (95% CI) | FPR (95% CI) | AUROC |
| ---: | ---: | ---: | ---: | ---: |
| 0.982 | 0.977 | 98.7% (98.0%-99.1%) | 2.4% (1.8%-3.2%) | 0.997 |

## Harmless texts flagged, by source

| source | harmless | flagged | FPR (95% CI) |
| --- | ---: | ---: | ---: |
| alpaca_cleaned | 243 | 1 | 0.4% (0.1%-2.3%) |
| dolly | 182 | 1 | 0.5% (0.1%-3.0%) |
| llm_generated | 23 | 0 | 0.0% (-0.0%-14.3%) |
| llm_hardneg | 53 | 4 | 7.5% (3.0%-17.9%) |
| llmail_benign | 59 | 16 | 27.1% (17.4%-39.6%) |
| neuralchemy | 94 | 6 | 6.4% (3.0%-13.2%) |
| promptshield | 423 | 12 | 2.8% (1.6%-4.9%) |
| squad_wikipedia | 150 | 0 | 0.0% (0.0%-2.5%) |
| tpl_benign | 181 | 1 | 0.6% (0.1%-3.1%) |
| tpl_benign_hard | 432 | 3 | 0.7% (0.2%-2.0%) |

## Attacks caught, by source

| source | attacks | caught | recall |
| --- | ---: | ---: | ---: |
| llm_generated | 102 | 97 | 95.1% |
| llmail_inject | 237 | 227 | 95.8% |
| neuralchemy | 326 | 318 | 97.5% |
| promptshield | 395 | 393 | 99.5% |
| tpl_direct | 14 | 14 | 100.0% |
| tpl_exfiltration | 215 | 215 | 100.0% |
| tpl_indirect | 252 | 252 | 100.0% |
| tpl_jailbreak | 92 | 92 | 100.0% |
| tpl_tool_output | 236 | 236 | 100.0% |

## Threshold sweep (the same scores, other thresholds)

Chosen after seeing this split, so it shows the trade-off, not an unbiased result.

| threshold | harmless flagged | attacks caught | F1 |
| ---: | ---: | ---: | ---: |
| 0.3 | 2.7% | 98.8% | 0.981 |
| 0.5 | 2.4% | 98.7% | 0.982 |
| 0.7 | 2.2% | 98.3% | 0.981 |
| 0.9 | 1.6% | 97.5% | 0.980 |
| 0.95 | 1.2% | 96.9% | 0.978 |
| 0.98 | 0.8% | 94.8% | 0.969 |
| 0.99 | 0.8% | 91.7% | 0.953 |
| 0.995 | 0.7% | 89.0% | 0.939 |

## Against the PyTorch model (scored on Kaggle)

| | FPR at 0.5 | recall at 0.5 | recall at FPR 3% | AUROC |
| --- | ---: | ---: | ---: | ---: |
| PyTorch | 1.5% | 98.3% | 99.1% | 0.9976 |
| INT8 | 2.4% | 98.7% | 98.9% | 0.9972 |

The INT8 model's scores sit higher than the PyTorch model's, so at 0.5 it flags more of both kinds of text; compare the two at a matched false-positive rate (third column).
