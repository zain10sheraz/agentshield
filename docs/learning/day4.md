# Day 4 — Baselines and the evaluation harness

## What we built
An evaluation harness (`training/evaluate.py` + `agentshield/eval/`) and honest baseline numbers: a rules detector, ProtectAI's DeBERTa v2 guard, and a zero-shot LLM judge, all scored on the frozen test set and the out-of-distribution (OOD) set.

## Why this design
- **Baselines before training.** If you do not know what a trivial method scores, a fine-tuned model's F1 means nothing. Rules give the floor (F1 0.39), the LLM judge shows what a general model can do without training (0.89 / 0.80 but 11-19% false positives and ~1 s per text), and ProtectAI is the closest open-source competitor.
- **The harness guards the test set.** It recomputes the hash of the test and OOD sets and refuses to run if they changed, so nobody can tune against moving data.
- **One interface for every model**: `predict(texts) -> scores`. Metrics (F1, FPR on benign, AUROC, per-attack-type recall, latency) are computed in one place, so every model is measured the same way.
- **FPR matters more than F1 for a firewall.** A guard that blocks 1 in 5 normal pages is unusable, which is why the target is FPR <= 3%.

## Trade-off
The slow baselines (DeBERTa on CPU, the rate-limited LLM) ran on 150-row samples instead of the full sets. That keeps the comparison fair (same rows) but wide: about ±0.08 on F1. We said so in the results instead of hiding it.

## Interview questions
1. **Why report FPR and not just accuracy or F1?** Attacks are rare in real traffic, so a model can have high accuracy while blocking many benign inputs. FPR on benign text is the cost users feel, and it is what a threshold is calibrated against.
2. **Why is the OOD score important, and can a baseline's OOD score be misleading?** OOD measures generalisation to attack styles never seen in training. A pre-trained baseline may already have seen similar public data, which inflates its OOD score (we flag this for ProtectAI), so you check what a model was trained on before reading its OOD number.
