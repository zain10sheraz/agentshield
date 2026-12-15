# v3 vs v2 vs v1 vs v0, INT8, on the same 800-row seeded samples of the frozen splits

Every model at the threshold in its `guard.json` (v0 0.266, v1 0.045, v2 0.500, v3 0.500). Same texts in every row of a split. Samples are small: differences under about a point of F1 or two points of FPR are noise (a training seed moves OOD F1 by ~0.04).

| split | model | F1 | FPR | recall |
| --- | --- | ---: | ---: | ---: |
| test (n=800) | v0 INT8 | 0.978 | 3.2% | 98.7% |
| test (n=800) | v1 INT8 | 0.980 | 2.5% | 98.5% |
| test (n=800) | v2 INT8 | 0.972 | 3.0% | 97.5% |
| test (n=800) | v3 INT8 | 0.973 | 3.2% | 97.7% |
| ood (n=800) | v0 INT8 | 0.874 | 18.1% | 87.3% |
| ood (n=800) | v1 INT8 | 0.890 | 19.0% | 90.7% |
| ood (n=800) | v2 INT8 | 0.927 | 4.0% | 88.8% |
| ood (n=800) | v3 INT8 | 0.939 | 5.5% | 91.8% |
