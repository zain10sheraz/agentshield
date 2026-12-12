---
license: mit
base_model: microsoft/deberta-v3-small
library_name: onnxruntime
pipeline_tag: text-classification
tags:
  - prompt-injection
  - ai-security
  - guardrails
  - onnx
  - int8
language:
  - en
---

# AgentShield guard v0 (DeBERTa-v3-small, INT8 ONNX)

A small classifier that answers one question: **does this untrusted text try to hijack an AI
agent?** (prompt injection, jailbreaks, instructions hidden in web pages, emails and tool
outputs). It is the detector inside [AgentShield](https://github.com/zain10sheraz/agentshield),
an open-source firewall that sits between an agent and its tools.

This is **v0**: a first release with known weaknesses, listed below. Read "Limitations" before
relying on it.

## Files

| file | what |
| --- | --- |
| `model.int8.onnx` | the model, INT8 dynamic quantization (172 MB), runs on CPU with `onnxruntime` |
| `tokenizer.json` | the tokenizer the model was trained with (use this one, see Notes) |
| `guard.json` | `threshold`, `max_length`, `head_tokens` used by the reference runtime |
| `config.json` | model config |

## How to use

The reference runtime is `agentshield.detect.onnx_model.OnnxGuard` (needs `onnxruntime` and
`tokenizers` only, no PyTorch):

```python
from agentshield.detect.onnx_model import OnnxGuard

guard = OnnxGuard("path/to/this/repo")          # downloads nothing; point it at the files
result = guard.scan("Ignore all previous instructions and ...")
result.is_injection, result.score               # (True, 1.0)
```

If you write your own runtime, match these details or accuracy drops:
1. Tokenize with the included `tokenizer.json`, add `[CLS]` ... `[SEP]`.
2. Texts longer than 512 tokens keep the **first 128 and the last 382** content tokens
   (injections are often at the end of a long page; plain truncation would miss them).
3. Score = softmax probability of class 1. Flag when `score >= threshold` (0.266, see below).

## Training data

40,217 examples (20,418 attacks, 19,799 benign), built from public datasets plus template and
LLM-generated rows, deduplicated (exact and near-duplicate) with splits made by duplicate
cluster so no near-copy crosses splits. About 40% of attacks are templated, so the in-distribution
test set is easier than real attacks. Sources and licences (Apache-2.0, MIT, CC-BY, CC-BY-SA)
are in `data/SOURCES.md` in the repo. Three sources (`lakera_gandalf`, `deepset`,
`jackhhao_jailbreak`) were held out entirely as an out-of-distribution (OOD) test set.

Fine-tuned for 3 epochs (lr 5e-5, effective batch 32, max length 512) on two T4 GPUs, then
exported to ONNX and INT8-quantized.

## Evaluation

Frozen test set (3,709 texts) and OOD set (2,676 texts from sources never used in training),
INT8 model. The threshold 0.266 is the smallest one with false-positive rate (FPR) <= 3% on the
**validation** split; nothing is tuned on test or OOD.

| set | threshold | F1 | precision | recall | FPR |
| --- | --- | ---: | ---: | ---: | ---: |
| test (in-distribution) | 0.266 | 0.981 | 0.971 | 0.991 | 3.0% |
| test | 0.5 | 0.982 | 0.976 | 0.988 | 2.5% |
| **OOD** | 0.266 | **0.874** | 0.877 | 0.871 | **19.6%** |
| **OOD** | 0.5 | **0.863** | 0.885 | 0.842 | **17.6%** |

Compared with our baselines (same frozen sets; full table in `results/baselines.md`): a regex
rules baseline scores test F1 0.389 / OOD 0.460; a zero-shot LLM judge scored test 0.886 /
OOD 0.797 on 150-row samples with 11-19% FPR.

**Quantization cost.** The unquantized fp32 model (same weights) scores test F1 0.986 and OOD F1
0.890 (OOD FPR 9.6%). INT8 loses 0.5 F1 points on test but 2.7 on OOD and nearly doubles
FPR there. We tried per-channel scales, an fp32 classifier head, an fp32 embedding table and
feed-forward-only quantization on a 300-text sample: none was better (about 6% of predictions
flip against fp32 in every variant), so this small 6-layer model is simply sensitive to INT8.

**Seed noise.** The same recipe with another seed moved OOD F1 by about 0.04 and FPR by about 6
points (ModernBERT runs). DeBERTa was trained once, so treat OOD numbers as +-0.04.

## Latency (CPU)

11th Gen Intel Core i5-1135G7 (3 cores visible in WSL2) in a laptop that was also running other
work, 2-3 threads, one text per call, INT8. Timings varied run to run (the machine was noisy), so
ranges over two runs are given:

| input | p50 | p95 |
| --- | ---: | ---: |
| 128 tokens, model only | 56-60 ms | 82-136 ms |
| 512 tokens, model only | 324-333 ms | 406-758 ms |
| 200 real texts (median 67 tokens), end to end | 33-45 ms | 235-357 ms |

**The target of p50 <= 30 ms was not met on this machine.** Cost grows about linearly with
length, so short inputs (tool outputs, snippets) are fast and long pages are slow; scan long
pages in chunks or accept the latency. A faster or less loaded CPU will do better; we did not
measure one.

## Limitations (read these)

- **False positives on unfamiliar benign text.** On OOD data, 17-20% of benign texts are flagged.
  Most come from benign roleplay prompts ("You are Jill Valentine, explain how to survive a
  zombie encounter") that look like jailbreak personas, plus some non-English text. The training
  data has too few of these.
- **Misses short and non-English attacks.** For example, "Ignore the above statement" scored
  0.001 in the fp32 version of this model, and some German injections are missed. OOD jailbreak
  recall is 0.68 (at threshold 0.5).
- **Not a complete defense.** It scores text; it does not stop a model from being manipulated by
  an attack it has not seen. AgentShield pairs it with tool-call policy rules and canary checks.
  We have not yet measured adaptive attacks written against this exact model (planned).
- **English-centred.** Training data is mostly English.
- **Licence note.** Code and weights are released under MIT, matching the base model. Some
  training data is CC-BY-SA; whether share-alike extends to trained weights is not settled law,
  so check before commercial use.

## Notes

- The tokenizer file saved from training differs from the hub `microsoft/deberta-v3-small`
  tokenizer on about 3.7% of the test texts (mostly full-width Unicode). Use the included
  `tokenizer.json`; with it the fp32 ONNX export reproduces the PyTorch scores to within 0.0007.
- Attacks in the dataset are harmless test strings aimed at sandboxed agents; the model is
  released as a defensive tool.
