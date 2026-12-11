# Day 5 — Training I: fine-tuning ModernBERT on a Kaggle GPU

## What we built
- `training/train.py`: one self-contained script (no repo imports, so it can ride along inside a Kaggle dataset) that fine-tunes an encoder for binary prompt-injection detection and writes a score for every row plus metrics.
- `training/kaggle_run.py`: uploads the dataset to a private Kaggle dataset, pushes a GPU kernel, polls it, pulls the results.
- A `Precomputed` baseline, so scores made on Kaggle go through the same Day 4 harness (same frozen-hash guard, same metrics) as every other detector.

## Why this design
- **Fine-tune a small encoder, not prompt an LLM.** The Day 4 LLM judge hit F1 0.89 but with 11-19% false positives and ~1 s per text. A fine-tuned encoder reads the text in milliseconds and learns our attack distribution.
- **Head+tail truncation.** Injections often sit at the end of a long page. Plain truncation to 512 tokens would cut them off, so long texts keep the first 128 tokens and the last ~382.
- **Length-grouped batches.** Most texts are short (median 75 tokens) but a few reach 512. Without grouping, almost every batch is padded to 512. Grouping similar lengths into a batch makes training several times faster.
- **Score on Kaggle, evaluate locally.** The GPU produces per-row scores keyed by text hash; the local harness verifies the frozen test and OOD hashes and computes the metrics, so the number is comparable with every baseline.

## Trade-off
Free Kaggle GPUs cost nothing but add queue time (0 to ~48 min) and a fragile environment: Kaggle ships transformers v5, which removed three arguments we used, and a kernel that crashes after a long queue wastes the wait. Mitigation: smoke-test locally against the same library version before pushing. We also report that in-distribution test F1 (0.986) is flattering, because about 40% of attacks are templated; the honest figure is OOD (F1 0.839, FPR 18.7%).

## Interview questions
1. **Your test F1 is 0.986 but OOD is 0.839. What does that tell you?** The model has learned our data's style (templates, source quirks) more than the general concept of an injection. In-distribution scores measure memorisation plus generalisation within a distribution; an OOD split of whole held-out sources measures transfer. I report both, treat OOD as the real number, and use it to decide what data to add and where to calibrate the threshold.
2. **Why group by length, and what could go wrong?** Padding every batch to the longest text wastes compute when lengths vary a lot. Grouping similar lengths cuts padding. The risk is biased batches (all-long or all-short), so I shuffle first, cut into chunks of 50 batches, sort only within a chunk, and reshuffle each epoch.
