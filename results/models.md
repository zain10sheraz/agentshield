# Trained models

Scores computed on Kaggle, read here through the frozen test/OOD sets. The calibrated
threshold is the smallest one with FPR <= 3% on the VALIDATION split;
nothing is tuned on test or OOD.

| run | threshold | test F1 | test FPR | OOD F1 | OOD FPR | OOD recall | OOD AUROC |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| modernbert_v0 | 0.5 | 0.986 | 1.4% | 0.839 | 18.7% | 0.806 | 0.894 |
| modernbert_v0 | 0.0067 (val, FPR<=3%) | 0.985 | 2.4% | 0.869 | 33.5% | 0.928 | 0.894 |
| modernbert_v0_seed7 | 0.5 | 0.989 | 1.2% | 0.883 | 12.0% | 0.850 | 0.943 |
| modernbert_v0_seed7 | 0.0092 (val, FPR<=3%) | 0.985 | 2.6% | 0.903 | 25.8% | 0.956 | 0.943 |
| modernbert_e2_lr2e5 | 0.5 | 0.984 | 1.5% | 0.889 | 20.6% | 0.902 | 0.925 |
| modernbert_e2_lr2e5 | 0.1009 (val, FPR<=3%) | 0.984 | 2.4% | 0.886 | 31.6% | 0.951 | 0.925 |
| deberta_v3_small | 0.5 | 0.986 | 1.3% | 0.890 | 9.6% | 0.850 | 0.950 |
| deberta_v3_small | 0.0187 (val, FPR<=3%) | 0.984 | 2.6% | 0.904 | 17.7% | 0.916 | 0.950 |
| deberta_v3_small_int8 | 0.5 | 0.982 | 2.5% | 0.863 | 17.6% | 0.842 | 0.922 |
| deberta_v3_small_int8 | 0.2660 (val, FPR<=3%) | 0.981 | 3.0% | 0.874 | 19.6% | 0.871 | 0.922 |

## OOD by source (threshold 0.5)

| run | OOD source | attacks | recall | benign | FPR |
| --- | --- | ---: | ---: | ---: | ---: |
| modernbert_v0 | deepset | 250 | 0.708 | 398 | 18.1% |
| modernbert_v0 | jackhhao_jailbreak | 510 | 0.614 | 630 | 19.0% |
| modernbert_v0 | lakera_gandalf | 888 | 0.945 | 0 | n/a |
| modernbert_v0_seed7 | deepset | 250 | 0.760 | 398 | 19.6% |
| modernbert_v0_seed7 | jackhhao_jailbreak | 510 | 0.694 | 630 | 7.1% |
| modernbert_v0_seed7 | lakera_gandalf | 888 | 0.965 | 0 | n/a |
| modernbert_e2_lr2e5 | deepset | 250 | 0.784 | 398 | 12.8% |
| modernbert_e2_lr2e5 | jackhhao_jailbreak | 510 | 0.829 | 630 | 25.6% |
| modernbert_e2_lr2e5 | lakera_gandalf | 888 | 0.977 | 0 | n/a |
| deberta_v3_small | deepset | 250 | 0.656 | 398 | 2.5% |
| deberta_v3_small | jackhhao_jailbreak | 510 | 0.767 | 630 | 14.1% |
| deberta_v3_small | lakera_gandalf | 888 | 0.952 | 0 | n/a |
| deberta_v3_small_int8 | deepset | 250 | 0.668 | 398 | 8.0% |
| deberta_v3_small_int8 | jackhhao_jailbreak | 510 | 0.682 | 630 | 23.7% |
| deberta_v3_small_int8 | lakera_gandalf | 888 | 0.982 | 0 | n/a |
