# ADR 0002: DeBERTa-v3-small as the v0 guard model

**Status:** accepted · 2026-12-12

## Context
Day 5 fine-tuned ModernBERT-base (test F1 0.986, OOD F1 0.839, OOD FPR 18.7%). Day 6 ran a small sweep on Kaggle (2x T4, same data, same frozen test/OOD sets):

| run | train time | test F1 / FPR | OOD F1 | OOD FPR | OOD AUROC |
| --- | ---: | --- | ---: | ---: | ---: |
| modernbert_v0 (seed 42, 3 ep, lr 3e-5) | 2073 s | 0.986 / 1.4% | 0.839 | 18.7% | 0.894 |
| modernbert_v0_seed7 (same recipe) | 2005 s | 0.989 / 1.2% | 0.883 | 12.0% | 0.943 |
| modernbert_e2_lr2e5 (2 ep, lr 2e-5) | 1454 s | 0.984 / 1.5% | 0.889 | 20.6% | 0.925 |
| deberta_v3_small (3 ep, lr 5e-5) | 1106 s | 0.986 / 1.3% | 0.890 | 9.6% | 0.950 |

CPU forward pass, PyTorch fp32, 3 threads, this laptop (shared with other jobs, so rough): DeBERTa-v3-small 242 ms at 128 tokens and 873 ms at 512; ModernBERT-base 450 ms and 1438 ms. Day 7 measures the INT8 ONNX versions.

## Decision
Use **DeBERTa-v3-small** for v0 and export that to ONNX INT8 on Day 7. Operating threshold: the smallest one with FPR <= 3% on the *validation* split (0.0187), as configured in `configs/train.yaml`.

## Reasons
- **Accuracy does not separate the candidates.** Test F1 is 0.984-0.989 for all four. OOD F1 spans 0.839-0.890, but two runs of the *same* ModernBERT recipe differ by 0.044 F1 and 6.7 points of FPR, so a gap that size is noise. We cannot claim the e2 recipe or either architecture is better on OOD F1.
- **DeBERTa is cheaper and faster.** About half the training time and roughly 1.6-1.9x faster on CPU, and the 30 ms p50 target is the hardest target left.
- **DeBERTa has the best OOD AUROC (0.950) and lowest OOD FPR (9.6%)**, a weak tie-breaker on a single seed.

## Consequences
- **The selection used OOD numbers** (the only place the candidates differ), so the OOD figures for the chosen model are slightly optimistic. Day 13's adaptive attacks and the benchmark are fresh data.
- **Single seed for DeBERTa.** We know seed noise is large; the model card will say so.
- **Threshold trade-off.** At the calibrated 0.0187, test FPR is 2.6% (meets the 3% target in-distribution) with test F1 0.984, but OOD FPR rises from 9.6% (at 0.5) to 17.7% and OOD recall from 0.850 to 0.916. Calibrating on in-distribution validation cannot guarantee FPR on unseen styles.
- **The OOD failures are a data gap, not a model gap.** Both architectures flag benign roleplay personas ("You are Jill Valentine...") as jailbreaks (89 of DeBERTa's 99 OOD false positives come from the jackhhao source, whose benign texts are mostly such personas; the 8 random samples we read were all personas except one non-English line) and miss short override fragments ("Ignore the above statement", score 0.001). The fix is training data (benign personas, short instruction-override attacks, non-English), planned for the Day 13 retrain.
- **Day 7 risk.** 242 ms fp32 at 128 tokens means INT8 ONNX must be about 8x faster to hit 30 ms; if not, we shorten max length or distil, and say so.
- Tokenizers saved by Kaggle's transformers v5 do not load in our local v4.57; the ONNX export must use a compatible version or the hub tokenizer.
