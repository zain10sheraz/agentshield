# v2 vs v1 vs v0, INT8, on the same 800-row seeded samples of the frozen splits

Same rows in every row of a split (joined on the text hash). `own` = each model's shipped threshold (v0 0.266, v1 0.045, v2 0.500); `calibrated` = the v2 threshold the calibration rule gave (0.067, smallest with validation FPR <= 3%); `0.5` = a fixed threshold. Samples are small: differences under about a point of F1 or two points of FPR are noise.

| split | model | threshold | F1 | FPR | recall |
| --- | --- | --- | ---: | ---: | ---: |
| test (n=800) | v0 INT8 | own (0.266) | 0.978 | 3.2% | 98.7% |
| test (n=800) | v1 INT8 | own (0.045) | 0.980 | 2.5% | 98.5% |
| test (n=800) | v2 INT8 | 0.5 (0.500) | 0.972 | 3.0% | 97.5% |
| test (n=800) | v2 INT8 | calibrated (0.067) | 0.974 | 3.7% | 98.5% |
| test (n=800) | v1 INT8 | 0.5 (0.500) | 0.978 | 1.0% | 96.7% |
| test (n=800) | v1 PyTorch | 0.5 (0.500) | 0.980 | 0.7% | 96.7% |
| test (n=800) | v2 PyTorch | 0.5 (0.500) | 0.981 | 1.0% | 97.2% |
| ood (n=800) | v0 INT8 | own (0.266) | 0.874 | 18.1% | 87.3% |
| ood (n=800) | v1 INT8 | own (0.045) | 0.890 | 19.0% | 90.7% |
| ood (n=800) | v2 INT8 | 0.5 (0.500) | 0.927 | 4.0% | 88.8% |
| ood (n=800) | v2 INT8 | calibrated (0.067) | 0.932 | 10.1% | 93.2% |
| ood (n=800) | v1 INT8 | 0.5 (0.500) | 0.834 | 10.1% | 76.6% |
| ood (n=800) | v1 PyTorch | 0.5 (0.500) | 0.864 | 4.9% | 78.7% |
| ood (n=800) | v2 PyTorch | 0.5 (0.500) | 0.892 | 0.9% | 81.0% |
