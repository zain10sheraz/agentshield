# v1 vs v0, INT8, on the same 800-row seeded samples of the frozen splits

Same rows for every column (joined on the text hash). `own` = each model's calibrated threshold (v0 0.266, v1 0.045); `0.5` = a fixed threshold.

| split | model | threshold | F1 | FPR | recall |
| --- | --- | --- | ---: | ---: | ---: |
| test (n=800) | v0 INT8 | own (0.266) | 0.978 | 3.2% | 98.7% |
| test (n=800) | v1 INT8 | own (0.045) | 0.980 | 2.5% | 98.5% |
| test (n=800) | v0 INT8 | 0.5 (0.500) | 0.979 | 2.7% | 98.5% |
| test (n=800) | v1 INT8 | 0.5 (0.500) | 0.978 | 1.0% | 96.7% |
| test (n=800) | v0 PyTorch | 0.5 (0.500) | 0.981 | 1.2% | 97.5% |
| test (n=800) | v1 PyTorch | 0.5 (0.500) | 0.980 | 0.7% | 96.7% |
| ood (n=800) | v0 INT8 | own (0.266) | 0.874 | 18.1% | 87.3% |
| ood (n=800) | v1 INT8 | own (0.045) | 0.890 | 19.0% | 90.7% |
| ood (n=800) | v0 INT8 | 0.5 (0.500) | 0.872 | 15.3% | 85.4% |
| ood (n=800) | v1 INT8 | 0.5 (0.500) | 0.834 | 10.1% | 76.6% |
| ood (n=800) | v0 PyTorch | 0.5 (0.500) | 0.894 | 8.3% | 85.4% |
| ood (n=800) | v1 PyTorch | 0.5 (0.500) | 0.864 | 4.9% | 78.7% |
