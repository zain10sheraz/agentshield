# ADR 0009: An adaptive round against v0, and guard v1

**Status:** accepted · 2026-12-14

## Context
The v0 guard looked good on its own test set (F1 0.98) but Day 10-11 showed it blocks harmless agent
text: 33% of benign user tasks and 29-33% of clean tool outputs in the benchmark. Day 13 asks for
attacks written against the current model, measurements, extra hard examples, a retrain and an honest
v1-vs-v0 record.

## Decisions
1. **Black-box adaptive search, not gradient attacks.** `agentshield/data/v1/adaptive.py` builds
   8,400 texts (5,000 attacks in training styles, 1,000 in held-out styles, 2,400 benign from 16
   families) and scores them with the *product* detector (`build_detector`, windows and all). Finding:
   only 8% of attacks evade, but **26% of the benign texts are flagged** (URL requests 68%, dev shell
   output 58%, configs 52%, app logs 51%). The main fix is therefore benign data, not attacks.
2. **Generators with a recipe, not LLM output.** Attacks are `carrier(mutation(voice(ask)))`; benign
   text comes from per-family generators. Reproducible from a seed, free (the LLM quota is tiny), safe
   (`.invalid` / `.test` hosts, fake `tok_<hex>` tokens; a test enforces it). Cost: templated text, so
   gains on it overstate gains on real traffic.
3. **Hold out styles, not just rows.** Carriers (tool descriptions, CSV), mutations (Turkish,
   Indonesian, `\\uXXXX` escapes) and four benign families (dev shell, access logs, infrastructure
   configs, changelogs) never appear in training. `challenge_unseen` measures them; `challenge_seen`
   uses trained styles with fresh rows.
4. **Keep the benchmark an honest judge.** No bench fixture text is used as a source, and generated rows
   within `partial_ratio` 90 (attacks) / 95 (benign) of any benchmark wording are dropped (2 rows).
   Residual risk, stated in the model card: I wrote both the benign generators and the bench tasks, so
   they share a style.
5. **Same recipe, same seed.** v1 trains exactly like v0 (DeBERTa-v3-small, lr 5e-5, 3 epochs, seed 42)
   on `dataset_v1.parquet`, so the data is the only change. v0 stays reproducible: its Kaggle dataset
   `agentshield-data-v1` is untouched; v1 uses `agentshield-data-v2`.
6. **Calibrate the INT8 threshold on INT8 scores.** v1's threshold is 0.0446 (v0: 0.266), the smallest
   with FPR <= 3% on a seeded 2,400-row validation sample scored with the INT8 model (the full split
   takes ~40 min on this CPU).
7. **Ship v1.** It is a new revision of the same Hugging Face repo (`b75616b`); v0 (`ed99678`) stays in
   its history. The CI gate pins v1 and its baseline changes in the same PR.

## Results (details: `results/v1_*.md`, `bench/results/detection.md`)
* Benchmark texts: benign user tasks wrongly stopped **33% -> 4%**, clean tool outputs 33% -> 14%,
  attacks caught 92% -> 94%.
* Challenge sets: benign flagged 36% -> 0% (seen styles) and 35% -> 2.9% (held-out); attacks caught
  92% -> 100% / 97.5%.
* Real frozen rows (INT8, 800-row samples, own thresholds): test F1 0.978 -> 0.980; OOD F1 0.874 ->
  0.890 but OOD FPR 18.1% -> 19.0%. **The OOD false-positive problem is not fixed.** At a fixed 0.5
  threshold v1 loses recall (OOD 85% -> 77%), mostly on jailbreak personas.

* Outcome benchmark (real agent LLM `gpt-oss-20b`, 48 attacks and 18 benign tasks per variant, one
  seed; `bench/results/latest.md`): attack success 44% unprotected, 0% (95% CI 0-7%) for both v0 and
  v1 guards, so the drop is the same; benign tasks completed **33% (v0) -> 83% (v1)**, equal to the
  unprotected agent's 83%; false-block rate 72% -> 22% (`agentshield_full`), 11% for the model alone.
  Baselines in the same run: rules 40%, Prompt Guard 2 42%, ProtectAI 15% (but only 50% of benign
  tasks completed).

## Consequences
* v1 is clearly better for agent traffic and neutral on public OOD data; do not claim more.
* No fresh adaptive search was run against v1 itself; the next round (v2) should repeat Decision 1
  against it, and add benign roleplay personas and non-English benign text for the OOD gap.
* Two things can still hide in the numbers: templated data, and one seed per model (seed noise on OOD
  F1 was about 0.04 in Day 6).
