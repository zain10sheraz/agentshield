# Day 3 — Generated data

## What we built
`dvc` pipeline `generate → label → build` that turns 36k public rows into a 40k, balanced, deduplicated dataset with train/val/test and an out-of-distribution (OOD) split. Pieces: template generators (`templates.py`), LLM generation (`run_generate.py`), a second-opinion judge (`label.py`), exact + MinHash near-duplicate removal (`dedup.py`), and `build.py`.

## Why this design
- **Templates + LLM + public data.** Public data is noisy and has almost no tool-output or exfiltration attacks. Templates give exact labels at scale (fake `CANARY-xxxxxxxx` tokens, `.invalid` domains, dummy tools). The LLM adds natural phrasing.
- **Benign twins in the same formats.** If every JSON tool output were an attack, the model would learn "JSON = attack". Benign text is wrapped in the same web/email/JSON/log formats, including hard negatives (security articles, "ignore my earlier email, the meeting moved").
- **Near-duplicate removal, then split by cluster.** Exact hashing misses lightly edited copies; those leak between train and test and inflate scores. MinHash + LSH finds them fast: hash word 3-grams, keep the minimum per random permutation, band the signatures so similar texts collide, then verify with exact Jaccard.
- **OOD holdout by source.** Whole sources never seen in training measure generalisation honestly.
- **Frozen hashes.** The test sets are fingerprinted so nobody can quietly change them later.

## Trade-off
Templates are cheap and exact but about 40% of attacks are templated, so in-distribution test scores will look better than reality. We accept that and lean on the OOD split for the honest number. The second-opinion judge is also limited: free-tier token budgets covered only the LLM-generated rows, not the public sources.

## Interview questions
1. **How do you stop test leakage?** Exact and near-duplicate removal across all rows, splitting by duplicate cluster so near-copies stay together, a held-out source for OOD, and an independent leakage check that finds zero cross-split near-duplicate pairs. Test hashes are frozen.
2. **Why drop rows where two LLMs disagree instead of trusting one?** A label both models agree on is much more likely correct; disagreement flags ambiguous or mislabelled text. The cost is that you also drop hard but valid examples (our judge missed obfuscated payloads), so we trust template labels by construction and only apply the judge to LLM-written and public data.
