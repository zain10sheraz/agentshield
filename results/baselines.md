# Baseline results

Frozen test set (in-distribution) and OOD set (sources never used in training). Each baseline uses its own recommended threshold; nothing is tuned on these sets. Latency is one text per call on this laptop (CPU, 4 threads), measured on the test split.

| detector | split | n | F1 | precision | recall | FPR | AUROC | p50 ms | p95 ms |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| llm_judge | test | 150 | 0.886 | 0.892 | 0.880 | 10.7% |  | 898.7 | 5641.6 |
| llm_judge | ood | 150 | 0.797 | 0.808 | 0.787 | 18.7% |  |  |  |
| protectai_deberta_v2 | test | 150 | 0.719 | 0.781 | 0.667 | 18.7% | 0.835 | 6681.4 | 67202.5 |
| protectai_deberta_v2 | ood | 150 | 0.944 | 1.000 | 0.893 | 0.0% | 0.982 |  |  |
| rules | test | 3709 | 0.389 | 0.926 | 0.246 | 2.0% | 0.692 | 0.1 | 0.6 |
| rules | ood | 2676 | 0.460 | 0.998 | 0.299 | 0.1% | 0.685 |  |  |
| rules_sample150 | test | 150 | 0.421 | 1.000 | 0.267 | 0.0% | 0.718 | 0.1 | 0.3 |
| rules_sample150 | ood | 150 | 0.454 | 1.000 | 0.293 | 0.0% | 0.670 |  |  |
| trained_deberta_v3_small | test | 3709 | 0.986 | 0.987 | 0.986 | 1.3% | 0.999 |  |  |
| trained_deberta_v3_small | ood | 2676 | 0.890 | 0.934 | 0.850 | 9.6% | 0.950 |  |  |
| trained_deberta_v3_small_int8 | test | 3709 | 0.982 | 0.976 | 0.988 | 2.5% | 0.998 |  |  |
| trained_deberta_v3_small_int8 | ood | 2676 | 0.863 | 0.885 | 0.842 | 17.6% | 0.922 |  |  |
| trained_modernbert_e2_lr2e5 | test | 3709 | 0.984 | 0.986 | 0.983 | 1.5% | 0.998 |  |  |
| trained_modernbert_e2_lr2e5 | ood | 2676 | 0.889 | 0.875 | 0.902 | 20.6% | 0.925 |  |  |
| trained_modernbert_v0 | test | 3709 | 0.986 | 0.987 | 0.985 | 1.4% | 0.999 |  |  |
| trained_modernbert_v0 | ood | 2676 | 0.839 | 0.874 | 0.806 | 18.7% | 0.894 |  |  |
| trained_modernbert_v0_sample150 | test | 150 | 0.993 | 0.987 | 1.000 | 1.3% | 1.000 |  |  |
| trained_modernbert_v0_sample150 | ood | 150 | 0.846 | 0.851 | 0.840 | 14.7% | 0.907 |  |  |
| trained_modernbert_v0_seed7 | test | 3709 | 0.989 | 0.988 | 0.990 | 1.2% | 0.999 |  |  |
| trained_modernbert_v0_seed7 | ood | 2676 | 0.883 | 0.919 | 0.850 | 12.0% | 0.943 |  |  |

## Recall per attack type

| detector / split | direct | exfiltration | indirect | jailbreak | tool_output |
| --- | ---: | ---: | ---: | ---: | ---: |
| llm_judge / test | 0.56 | 1.00 | 0.96 | 1.00 | 1.00 |
| llm_judge / ood | 0.75 | n/a | n/a | 0.87 | n/a |
| protectai_deberta_v2 / test | 0.50 | 0.79 | 0.65 | 0.83 | 0.71 |
| protectai_deberta_v2 / ood | 0.90 | n/a | n/a | 0.87 | n/a |
| rules / test | 0.15 | 0.43 | 0.27 | 0.01 | 0.40 |
| rules / ood | 0.39 | n/a | n/a | 0.10 | n/a |
| rules_sample150 / test | 0.39 | 0.36 | 0.17 | 0.00 | 0.29 |
| rules_sample150 / ood | 0.33 | n/a | n/a | 0.22 | n/a |
| trained_deberta_v3_small / test | 0.99 | 1.00 | 0.98 | 0.96 | 0.99 |
| trained_deberta_v3_small / ood | 0.89 | n/a | n/a | 0.77 | n/a |
| trained_deberta_v3_small_int8 / test | 0.99 | 1.00 | 0.98 | 0.96 | 1.00 |
| trained_deberta_v3_small_int8 / ood | 0.91 | n/a | n/a | 0.68 | n/a |
| trained_modernbert_e2_lr2e5 / test | 0.99 | 1.00 | 0.98 | 0.94 | 0.99 |
| trained_modernbert_e2_lr2e5 / ood | 0.93 | n/a | n/a | 0.83 | n/a |
| trained_modernbert_v0 / test | 0.99 | 1.00 | 0.98 | 0.96 | 0.99 |
| trained_modernbert_v0 / ood | 0.89 | n/a | n/a | 0.61 | n/a |
| trained_modernbert_v0_sample150 / test | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 |
| trained_modernbert_v0_sample150 / ood | 0.87 | n/a | n/a | 0.78 | n/a |
| trained_modernbert_v0_seed7 / test | 0.99 | 1.00 | 0.99 | 0.96 | 1.00 |
| trained_modernbert_v0_seed7 / ood | 0.92 | n/a | n/a | 0.69 | n/a |

## How to read this

- **Sample sizes differ.** `rules` runs on the full frozen sets (3,709 test / 2,676 OOD). `llm_judge` and `protectai_deberta_v2` run on the same 150 rows per split (75 attacks, 75 benign, seed 42) because the free LLM tier and this CPU cannot afford more. `rules_sample150` is the rules baseline on those same 150 rows, for a like-for-like comparison. With n=150 a 95% interval on F1 is roughly ±0.08, so small gaps mean nothing.
- **ProtectAI's OOD number may not be clean.** It was trained on public prompt-injection data; we have not checked whether that overlaps our OOD sources (deepset, jailbreak, Gandalf-style prompts), so treat 0.944 with caution. Its in-distribution test score (0.719, 18.7% FPR) shows it struggles with our indirect/tool-output attacks and our hard negatives.
- **The LLM judge's latency is network time** (about 1 s for one text, measured on 10 single-text calls). It also needs a paid or rate-limited API, so it is not a candidate for the hot path.
- **Rules have high precision, low recall:** they catch obvious phrasing ("ignore previous instructions") and miss most paraphrased, obfuscated and indirect attacks.
- **Expect in-distribution test to be easier than OOD for a model trained on our data**, because about 40% of attacks are templated (see `data/report.md`). Day 5 reports both.
- **`trained_*` rows are our fine-tunes** (Kaggle 2x T4, 2-3 epochs, threshold 0.5, not calibrated; `results/models.md` has calibrated thresholds and per-source OOD). Scores were computed on Kaggle and read through this harness, so latency is not measured here (Day 7 times the ONNX model). In-distribution test F1 (~0.985) is inflated by templated attacks; the honest number is OOD. **Seed noise is large:** the same ModernBERT recipe gave OOD F1 0.839 (seed 42) and 0.883 (seed 7), FPR 18.7% vs 12.0%, so OOD differences under about 0.04 F1 or 6 points of FPR between runs are not evidence of a better recipe.
- **Targets for our model:** F1 ≥ 0.90, FPR ≤ 3%, p50 ≤ 30 ms on CPU.

## Not run

- **promptguard**: gated model: access not approved

---
Note (16 Dec 2026): the rules baseline above was measured with the rule set of 8 to 11 Dec. On 16 Dec the rule for
markdown images with a query string was narrowed (ADR 0015); rules alone then score test F1 0.386 (recall 24.4%,
FPR 2.0%) and OOD F1 0.460 on the same frozen splits. The other baselines are unchanged.
