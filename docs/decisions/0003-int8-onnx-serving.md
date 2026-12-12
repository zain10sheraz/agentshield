# ADR 0003: Serve the guard as dynamic-INT8 ONNX, and accept the accuracy and latency cost

**Status:** accepted · 2026-12-12

## Context
ADR 0002 chose DeBERTa-v3-small. Day 7 had to make it run on a CPU without PyTorch, within 30 ms p50 and with at most 1 F1 point lost. Measured on the frozen sets, against the PyTorch scores computed on Kaggle:

| model | test F1 / FPR | OOD F1 / FPR | OOD AUROC | size | CPU latency, 128 tokens (p50) |
| --- | --- | --- | ---: | ---: | ---: |
| PyTorch fp32 (Kaggle) | 0.986 / 1.3% | 0.890 / 9.6% | 0.950 | 142M params | 242 ms (PyTorch, earlier laptop run) |
| ONNX fp32 | same scores to 0.0007 | same | same | 568 MB | 98 ms |
| **ONNX INT8 dynamic (shipped)** | 0.982 / 2.5% | 0.863 / 17.6% | 0.922 | 172 MB | 56-60 ms |

Latency: 11th Gen i5-1135G7, 2-3 threads, one text per call, noisy machine (two runs; ranges given). Real texts (median 67 tokens) end to end: p50 33-45 ms, p95 235-357 ms. 512 tokens: about 325-333 ms.

## Decision
Ship `model.int8.onnx` (dynamic INT8) with a threshold calibrated on the INT8 model's own validation scores (0.266, FPR <= 3% on val), loaded by `agentshield.detect.onnx_model.OnnxGuard`. Published at `ekfevkvk/agentshield-guard` with a model card that states the weak numbers.

## Reasons
- ONNX Runtime removes PyTorch and transformers from serving; the tokenizer runs from the saved `tokenizer.json` with the `tokenizers` library.
- The fp32 export is exact (max score difference 0.0007 on 376 texts, 0 flips), so the whole accuracy loss is quantization, which we can measure and bound.
- INT8 is 1.7x faster and 3.3x smaller than fp32 ONNX.

## What we tried to reduce the quantization loss (300 paired texts)
Per-channel scales, fp32 classifier head, fp32 embedding table (468 MB), and feed-forward-only INT8 (attention in fp32). All flipped 17-19 of 300 predictions against fp32, versus 18 for plain INT8. None helped, and FFN-only was slower and larger, so the plain model stays. The 6-layer model is sensitive to INT8 whichever layers are quantized.

## Consequences (honest)
- **p50 <= 30 ms is not met on this laptop** for 128-token inputs (56-60 ms) and only borderline for typical short texts (33-45 ms). Latency grows about linearly with length. Options that keep the model: scan long pages in chunks, run on a faster CPU, or use fewer threads under load. Options that change it: drop layers or distil to a smaller model (Day 13 retrain).
- **<= 1 F1 point drop is met on test (-0.47 points) but not on OOD (-2.7 points, FPR 9.6% -> 17.6%).** The user-facing risk is false positives on unfamiliar benign text. An fp32 ONNX file (`training/export_onnx.py`) is available if accuracy matters more than latency.
- The calibrated threshold gives test FPR 2.99% (at the 3% line) but OOD FPR 19.6%.
- **Use the saved `tokenizer.json`.** The hub tokenizer differs on about 3.7% of test texts (mostly full-width Unicode) and shifts scores by up to 0.14.
- CI skips the ONNX tests unless `onnxruntime`, `onnx` and `tokenizers` are installed (they use `pytest.importorskip`).
