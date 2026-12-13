# ADR 0008: The CI model gate and the live dashboard

**Status:** accepted · 2026-12-13

## Context
Day 12 needs two things: a pull request that makes the guard worse must fail CI, and the gateway's decisions must be watchable live. CI has no GPU, no `data/dataset.parquet` (git-ignored, DVC) and no model weights (172 MB, not in git).

## Decisions
1. **The gate scores the published model at a pinned revision.** `configs/gate.yaml` names the Hugging Face repo and a commit hash; CI downloads only the four needed files and caches them. A different model is therefore a reviewed change to that file, not something that sneaks in. Locally `--model-dir` uses a folder.
2. **The gate set is a committed sample, not the full test set.** 700 rows (400 test, 300 OOD, balanced, spread over sources) drawn deterministically from the *frozen* splits after re-checking the frozen hashes. Share-alike sources (dolly, squad) are excluded so the file can be redistributed with attribution only. It is evaluation data and never enters training. Because it is source-balanced and hard-negative-heavy, its false-positive rate is higher than on the full test split (7.0% against 3.0%), so the 3% project target is still measured by `training/evaluate.py`.
3. **The gate runs the product's code path** (`build_detector`: rules, then the model over windows, with the policy's threshold), not a bare model call. That way a change to the rules, the windowing, the threshold or the policy file is gated too, not only a new model. This was shown, not assumed: raising `injection_threshold` to 0.95 in a throwaway PR (#11, closed) turned the check red in CI with the same numbers as locally (OOD F1 0.838 to 0.769).
4. **Relative to a baseline, with tolerances and floors.** The baseline is committed (`results/gate_baseline.json`) and inference is deterministic, so the same code and model reproduce it exactly; tolerances (F1 -0.01 test / -0.02 OOD, FPR +0.01 / +0.03) only absorb runtime differences. Absolute floors (test F1 0.90, test FPR 0.10) catch a bad baseline being committed. Latency is reported, not gated: CI runners are too noisy.
5. **The dashboard is part of the gateway, with no new dependencies.** `/dashboard` serves one HTML file (no external scripts or fonts) that polls `/stats` and `/decisions`, which read the decision log. Three record kinds are normalised into four verdicts (allow, redact, needs approval, block); a flagged raw `/scan` counts as block. Verdict colours are the reserved status colours and are always paired with an icon and a label.

## Consequences
* The gate protects against regressions in what we ship, not against the dataset: a retrain on Day 13 produces a new model, a new pinned revision and a new baseline in one reviewed PR.
* The dashboard has no authentication. It exposes only hashes, lengths and canary-scrubbed previews, but the gateway should stay on a trusted network (stated on the page and in `docs/usage.md`).
* Cut from Day 12: the AutoSRE integration demo (a stretch item, first in the cut order after the dashboard).
