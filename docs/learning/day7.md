# Day 7 — Optimize and publish: ONNX, INT8 and the Hugging Face release

## What we built
- An exporter (PyTorch -> ONNX) that proves the exported graph gives the same logits, and a quantizer (INT8).
- `OnnxGuard`: the detector the gateway will call. It needs only `onnxruntime` and `tokenizers`, no PyTorch.
- A latency benchmark, a scorer for the full frozen sets, and the public model page with an honest model card.

## Why this design
- **ONNX** is a portable file format for a trained network. Running it with ONNX Runtime drops PyTorch and transformers from serving, which makes the install small and the CPU path faster.
- **Dynamic INT8 quantization** stores weights as 8-bit integers (4x smaller) and quantizes activations on the fly, so it needs no calibration data. The price is a small accuracy loss that must be measured, not assumed.
- **Prove each step against the one before.** fp32 ONNX vs PyTorch (max difference 0.0007), then INT8 vs fp32. That is how we found that the entire accuracy loss is quantization and that the tokenizer file matters (the hub tokenizer differs on 3.7% of texts).
- **Calibrate the threshold on the model you ship.** Quantization shifts scores, so the INT8 model gets its own validation-calibrated threshold (0.266, not the fp32 model's 0.0187).

## Trade-off
INT8 gave 1.7x speed and 3.3x less size for -0.5 F1 points on test but -2.7 on OOD and nearly double the false-positive rate on unfamiliar text; it still did not reach 30 ms p50 on this laptop. We tried four gentler quantization settings and none helped, so we shipped the simple one and wrote the cost into the model card and ADR 0003 instead of hiding it. The alternatives are a faster CPU, a smaller distilled model (Day 13), or the fp32 ONNX file when accuracy matters more than latency.

## Interview questions
1. **Why not just trust that INT8 is "about as accurate"?** Because it depends on the model and the data: on our in-distribution test set the loss was 0.5 F1 points, but on out-of-distribution text it was 2.7 points and the false-positive rate doubled. A small 6-layer model has less redundancy to absorb rounding error. You measure on the sets that expose the weakness, and you compare against the unquantized model's scores row by row.
2. **How do you check an exported model is correct?** Run the original and the exported model on the same inputs of several shapes (including padding and different lengths) and compare logits (we got 2.9e-6), then compare end-to-end scores on real data (0.0007, no class flips). A matching test shape alone can hide errors in dynamic axes.
