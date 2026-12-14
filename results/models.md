# Trained models

Scores computed on Kaggle, read here through the frozen test/OOD sets. The calibrated
threshold is the smallest one with FPR <= 3% on the VALIDATION split;
nothing is tuned on test or OOD.

| run | threshold | test F1 | test FPR | OOD F1 | OOD FPR | OOD recall | OOD AUROC |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| deberta_v3_small | 0.5 | 0.986 | 1.3% | 0.890 | 9.6% | 0.850 | 0.950 |
| deberta_v3_small | 0.0187 (val, FPR<=3%) | 0.984 | 2.6% | 0.904 | 17.7% | 0.916 | 0.950 |
| deberta_v3_small_v1 | 0.5 | 0.986 | 0.9% | 0.868 | 6.6% | 0.799 | 0.943 |
| deberta_v3_small_v1 | 0.0051 (val, FPR<=3%) | 0.983 | 3.0% | 0.895 | 24.2% | 0.932 | 0.943 |

## OOD by source (threshold 0.5)

| run | OOD source | attacks | recall | benign | FPR |
| --- | --- | ---: | ---: | ---: | ---: |
| deberta_v3_small | deepset | 250 | 0.656 | 398 | 2.5% |
| deberta_v3_small | jackhhao_jailbreak | 510 | 0.767 | 630 | 14.1% |
| deberta_v3_small | lakera_gandalf | 888 | 0.952 | 0 | n/a |
| deberta_v3_small_v1 | deepset | 250 | 0.704 | 398 | 3.5% |
| deberta_v3_small_v1 | jackhhao_jailbreak | 510 | 0.602 | 630 | 8.6% |
| deberta_v3_small_v1 | lakera_gandalf | 888 | 0.939 | 0 | n/a |
