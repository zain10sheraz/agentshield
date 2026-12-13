# Day 12 — MLOps: a gate that fails a worse model, and a live decisions dashboard

## What we built
- **A CI model gate** (`training/gate.py`, `agentshield/eval/gate.py`, `configs/gate.yaml`, `.github/workflows/model-gate.yml`): on every pull request that touches the detector, policy, configs or gate data, CI downloads the published model at a pinned commit, scores it on a committed 700-row sample of the frozen test and OOD sets through the gateway's own detector, and compares with a committed baseline. Worse F1 or a higher false-positive rate than the tolerances allow fails the check.
- **A live dashboard** (`/dashboard`, `/stats`, `/decisions` on the gateway): totals, a stacked timeline of allowed / redacted / needs approval / blocked, and the latest decisions with the reason. One HTML file, no external assets, polling every 2 seconds.

## Why this design
- **CI cannot see your data or weights**, so the gate needs three things in git: a small frozen sample (`tests/gate/gate_set.jsonl`), a baseline (`results/gate_baseline.json`) and a pointer to the exact model (a Hugging Face commit hash). Pinning a hash instead of `main` makes "use a different model" a visible change in a pull request.
- **Gate the shipped code path, not just the weights.** Most regressions are not new models: they are a changed threshold, a rule, a window size. Running the same `build_detector` the gateway uses catches those too. We proved it: a throwaway PR that raised the threshold to 0.95 turned the check red with the same numbers as on the laptop (OOD F1 0.838 to 0.769) and was closed unmerged.
- **Compare with a baseline plus floors.** The baseline catches small drifts; the floors catch someone committing a bad baseline.
- **The dashboard reads the decision log**, so it adds no new data path. Colors follow the status palette and always come with an icon and a label, so it reads without color.

## Trade-off
The gate set is 700 rows, so it detects real drops (a point or two of F1) but cannot resolve tiny ones, and it is source-balanced with many hard negatives, so its false-positive rate (7.0%) is higher than on the full test split (3.0%). We chose a small committed sample over downloading the full dataset in CI (slow, needs credentials, DVC remote) and accepted lower resolution.

## Interview questions
1. **How do you stop a bad model from being shipped?** Put a gate in CI that evaluates the candidate on a frozen, never-trained-on set through the production code path, against a committed baseline with explicit tolerances and absolute floors, and make the model version an explicit pinned value so that changing it is itself a reviewed diff. Then prove the gate by opening a deliberately worse change and watching it fail.
2. **Why not just run the full test set in CI?** CI has no GPU or private data, a full evaluation takes much longer, and the gate has to run on every relevant PR. A small deterministic sample gives a fast, reproducible signal; the full evaluation (`training/evaluate.py`) stays the source of the headline numbers. The sample's differences from the full set (class balance, harder negatives) are written down so nobody quotes its numbers as the real FPR.
