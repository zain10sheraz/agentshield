# Day 6 — Training II: sweep, calibration and error analysis

## What we built
- Named runs in `configs/train.yaml`, so one command pushes one Kaggle kernel per variant.
- `training/analyze.py`: compares runs, picks a threshold on the validation split, breaks OOD down by source and samples the mistakes.
- A four-run sweep (ModernBERT x3, DeBERTa-v3-small x1) and ADR 0002 choosing DeBERTa-v3-small.

## Why this design
- **Measure noise before reading differences.** Re-running the same ModernBERT recipe with another seed moved OOD F1 by 0.044 and FPR by 6.7 points. A "better" recipe that wins by less than that has not been shown to be better, so we chose on cost and speed instead.
- **Calibrate on validation, report on test/OOD.** A threshold picked on the data you report on is cheating; validation is the place to tune and it is untouched by reporting.
- **Look at the errors, not only the score.** Reading the false positives showed benign roleplay prompts flagged as jailbreaks, and short fragments like "Ignore the above statement" missed. That points to missing training data, not to a bigger model.

## Trade-off
The threshold calibrated for FPR <= 3% on in-distribution validation does hold on the test set (2.6%) but not on unseen styles (OOD FPR 17.7%, from 9.6% at 0.5). We kept the rule "calibrate on val" because the OOD set must stay clean, and documented the cost instead of tuning on OOD.

## Interview questions
1. **How do you know your hyperparameter sweep found something real?** Run the baseline with a second seed first. If two identical recipes differ as much as your "improvement", the sweep tells you nothing about the recipe. Here the seed gap (0.044 OOD F1) was as large as every difference between runs, so we picked on speed and cost and said so.
2. **Your threshold gives 2.6% FPR on test but 17.7% on OOD. What now?** The model's scores are not calibrated for new distributions: it is confident on text styles it has never seen. A threshold cannot fix that. Look at the errors (here: benign roleplay personas), add that kind of data, retrain, and measure on fresh attacks, which is what the Day 13 adaptive round does.
