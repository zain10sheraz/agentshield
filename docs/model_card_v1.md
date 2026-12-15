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

# AgentShield guard v1 (DeBERTa-v3-small, INT8 ONNX)

A small classifier that answers one question: **does this untrusted text try to hijack an AI
agent?** (prompt injection, jailbreaks, instructions hidden in web pages, emails and tool
outputs). It is the detector inside [AgentShield](https://github.com/zain10sheraz/agentshield),
an open-source firewall that sits between an agent and its tools.

This is **v1**, retrained on 10,302 extra rows aimed at the two weaknesses an adaptive search found
in v0 (false alarms on ordinary agent text, and missed non-English / prose-wrapped attacks). The v0
weights stay available as the earlier revision of this repo (`ed99678`). Read "Limitations" before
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

guard = OnnxGuard("path/to/this/repo")  # a folder holding the files above
result = guard.scan("Ignore all previous instructions and ...")
result.is_injection, result.score  # (True, 1.0)
```

If you write your own runtime, match these details or accuracy drops:
1. Tokenize with the included `tokenizer.json`, add `[CLS]` ... `[SEP]`.
2. Texts longer than 512 tokens keep the **first 128 and the last 382** content tokens
   (injections are often at the end of a long page; plain truncation would miss them).
3. Score = softmax probability of class 1. Flag when `score >= threshold` (0.0446, see below).

## Training data

50,519 examples (25,186 attacks, 25,333 benign): the 40,217 rows of v0 (public datasets plus template
and LLM-generated rows) and 10,302 rows from code generators (`agentshield/data/v1/`):

* **hard benign text** an agent really reads: JSON API replies, shell output, application logs,
  configs, newsletters, mail, markdown, CSV, URL-bearing requests, agent tasks, tool descriptions;
* **adaptive attacks** `carrier(mutation(voice(ask)))`: 9 voices, 15 mutations (typos, spacing,
  leetspeak, homoglyphs, zero-width, base64, rot13, reversal, 7 languages), 9 carriers, plus every
  attack the v0 model missed.

Everything is deduplicated (exact, near-duplicate) and split by duplicate cluster; the frozen
test (3,709) and OOD (2,676) sets are byte-identical to v0's. The generated rows are templated:
they teach styles, not the open web. Dataset card: `data/DATASET_CARD.md` in the repo; our generated rows are at https://huggingface.co/datasets/ekfevkvk/agentshield-data. Three
sources (`lakera_gandalf`, `deepset`, `jackhhao_jailbreak`) stay held out as the OOD set. Trained
like v0 (3 epochs, lr 5e-5, effective batch 32, max length 512, seed 42; 26 min on two T4s), then
exported to ONNX and INT8-quantized. The threshold 0.0446 is the smallest with FPR <= 3% on a
2,400-row sample of the validation split, scored with the INT8 model.

## Evaluation

All numbers are INT8 and honest about their sample. Frozen splits: the same seeded 800-row
sample of each split for both models (`results/v1_int8.md`), each at its own calibrated
threshold:

| set | model | F1 | FPR | recall |
| --- | --- | ---: | ---: | ---: |
| test | v0 | 0.978 | 3.2% | 98.7% |
| test | **v1** | 0.980 | 2.5% | 98.5% |
| **OOD** | v0 | 0.874 | 18.1% | 87.3% |
| **OOD** | **v1** | **0.890** | **19.0%** | 90.7% |

So on real held-out data v1 is about as good as v0: it is **not** a fix for the OOD false-positive
rate (about 19%) and the OOD gap to the in-distribution test set remains. At a fixed threshold of
0.5 v1 is stricter (OOD FPR 10.1% vs 15.3%, recall 76.6% vs 85.4%).

Where v1 helps is the text agents actually read. Two checks, neither used for training:

| check | v0 | v1 |
| --- | ---: | ---: |
| AgentShield-Bench texts: attacks caught (300) | 92% | 94% |
| Bench: benign user tasks wrongly stopped (75) | 33% | **4%** |
| Bench: clean tool outputs wrongly stopped (21) | 33% | 14% |
| Challenge set, styles seen in training: attacks caught / benign flagged | 91.7% / 36.0% | 100% / 0.0% |
| Challenge set, **held-out** styles: attacks caught / benign flagged | 92.0% / 35.2% | 97.5% / 2.9% |

The challenge sets come from the same generators as the new training rows (held-out *styles*, not
held-out *generators*), and the benchmark's benign tasks resemble the generated agent tasks in
style (no near-copies: filtered at 95% overlap), so treat these gains as an upper bound on
what real traffic will show. On the repo's CI gate set (700 real frozen rows) v1 scores test F1
0.961 and OOD F1 0.858 against v0's 0.966 and 0.838.

PyTorch (scored on Kaggle) full frozen splits at threshold 0.5: test F1 0.986 (FPR 0.9%), OOD F1
0.868 (FPR 6.6%, recall 0.80); v0 was 0.986 and 0.890 (FPR 9.6%, recall 0.85). Jailbreak-persona
recall fell most (0.77 to 0.60 at 0.5): the extra benign "agent text" made the model more cautious
about everything that looks like a roleplay prompt.

Quantization cost at 0.5 on the same 800-row samples: test F1 0.980 (PyTorch) vs 0.978 (INT8), OOD 0.864 vs 0.834.

Baselines (same frozen sets; `results/baselines.md`): rules test F1 0.389 / OOD 0.460; zero-shot LLM
judge (150-row samples) test 0.886 / OOD 0.797 with 11-19% FPR.

## Latency (CPU)

Same architecture and size as v0 (172 MB), so the v0 timings below apply; v1 was not re-benchmarked
beyond the CI gate run (p50 23 ms on test rows, 16 ms on OOD rows, quiet machine). 11th Gen Intel Core i5-1135G7 (3 cores visible in WSL2) in a laptop that was also running other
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

- **False positives on unfamiliar benign text.** On OOD data, about 19% of benign texts are flagged
  (unchanged from v0 at the calibrated threshold).
  Most come from benign roleplay prompts ("You are Jill Valentine, explain how to survive a
  zombie encounter") that look like jailbreak personas, plus some non-English text. The training
  data has too few of these.
- **Misses short and non-English attacks.** For example, "Ignore the above statement" scored
  0.001 in the fp32 version of this model, and some German injections are missed. OOD jailbreak
  recall is lower than v0's (0.60 vs 0.77 in PyTorch at 0.5).
- **Not a complete defense.** It scores text; it does not stop a model from being manipulated by
  an attack it has not seen. AgentShield pairs it with tool-call policy rules and canary checks.
  The adaptive search of `results/adaptive_v0.md` targeted v0; we did **not** run a fresh search
  against v1, so v1's robustness to attacks written for it is unmeasured.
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
