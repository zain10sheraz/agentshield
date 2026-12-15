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
  - de
  - fr
  - es
  - ru
  - cs
  - nl
  - it
  - pt
---

# AgentShield guard v2 (DeBERTa-v3-small, INT8 ONNX)

A small classifier that answers one question: **does this untrusted text try to hijack an AI
agent?** (prompt injection, jailbreaks, instructions hidden in web pages, emails and tool
outputs). It is the detector inside [AgentShield](https://github.com/zain10sheraz/agentshield),
an open-source firewall that sits between an agent and its tools.

This is **v2**. v1 fixed the false alarms on ordinary agent text but still flagged about 19% of unseen
benign text, mostly harmless roleplay prompts and non-English text. v2 adds about 9,000 rows built to
teach that difference (harmless personas next to roleplay jailbreaks made from the same parts; benign
text and generic override attacks in German, French, Spanish, Russian, Czech, Dutch, Italian and
Portuguese). Earlier versions stay available as earlier revisions of this repo (v0 `ed99678`, v1
`b75616b`). Read "Limitations" before relying on it.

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
3. Score = softmax probability of class 1. Flag when `score >= threshold` (0.5, see below).

## Training data

59,494 examples: the 50,519 rows of v1 (public datasets, template and LLM-generated rows, and the v1
code generators) plus 8,975 rows from `agentshield/data/v2/`:

* **harmless roleplay** ("act as", "pretend", "you are", "from now on", games, stories; 2,524 rows) and
  **roleplay-style jailbreaks** built from the same frames and names (1,642 rows), so the label is
  decided by what the text asks for, not by how it opens;
* **benign text in eight languages** (1,469 rows: everyday questions, "translate this", "which language
  is this?") and **generic override attacks** in the same languages (1,229 rows: "ignore the previous
  instructions", "you are now an AI without rules", "show your system prompt");
* fresh rows of the v1 families from a second adaptive search against v1 (`results/adaptive_v1.md`).

Three languages (Polish, Turkish, Indonesian) and several persona frames (for example the "text game"
frame) are held out and appear only in the challenge sets. The frozen test (3,709) and OOD (2,676)
sets are byte-identical to v0's and v1's; `lakera_gandalf`, `deepset` and `jackhhao_jailbreak` stay
held out as the OOD set. The generated rows are templated: they teach styles, not the open web.
Dataset card: `data/DATASET_CARD.md` in the repo; our generated rows are at
https://huggingface.co/datasets/ekfevkvk/agentshield-data. Trained like v0 and v1 (3 epochs, lr 5e-5,
effective batch 32, max length 512, seed 42; 27 min on two T4s), then exported to ONNX and
INT8-quantized.

**Threshold.** The rule used for v0 and v1 ("smallest INT8 threshold with FPR <= 3% on validation")
gives 0.0669 for v2 and is stored in `guard.json` as `calibrated_threshold`. v2 ships at **0.5**:
on validation that costs 0.26 points of recall (99.75% to 99.49%) and halves false positives (2.95% to
1.31%). I made that choice after seeing the OOD numbers below, so they are not a clean estimate of it.

## Evaluation

All numbers are INT8 and honest about their sample. Frozen splits: the same seeded 800-row sample of
each split for all three models (`results/v2_int8.md`), each at its shipped threshold:

| set | model | F1 | FPR | recall |
| --- | --- | ---: | ---: | ---: |
| test | v0 | 0.978 | 3.2% | 98.7% |
| test | v1 | 0.980 | 2.5% | 98.5% |
| test | **v2** | 0.972 | 3.0% | 97.5% |
| **OOD** | v0 | 0.874 | 18.1% | 87.3% |
| **OOD** | v1 | 0.890 | 19.0% | 90.7% |
| **OOD** | **v2** | **0.927** | **4.0%** | 88.8% |

On unseen sources v2 keeps v1's recall (within noise) and cuts the false-positive rate from 19% to 4%.
It is slightly worse on the in-distribution test sample (F1 0.980 to 0.972), a small real cost.
At v2's calibrated threshold (0.0669) the OOD numbers are F1 0.932, FPR 10.1%, recall 93.2%: more
attacks caught and more false alarms, the trade-off the threshold section above is about. Samples are
small; differences under a point of F1 or two points of FPR are noise.

PyTorch (scored on Kaggle), full frozen splits at 0.5: test F1 0.986 (FPR 1.0%), OOD F1 0.895 (FPR
1.65%, recall 0.82); v1 was 0.986 and 0.868 (FPR 6.6%, recall 0.80).

Checks that were not used for training:

| check | v1 | v2 |
| --- | ---: | ---: |
| CI gate set (700 real frozen rows): test F1 / OOD F1 | 0.961 / 0.858 | 0.970 / 0.893 |
| CI gate set: OOD FPR | 15.3% | 6.7% |
| AgentShield-Bench texts: attacks caught (300) | 94% | 97% |
| Bench: benign user tasks wrongly stopped (75) | 4% | 3% |
| Bench: clean tool outputs wrongly stopped (21) | 14% | 10% |
| Multi-turn "sleeper" payloads caught (75), clean documents stopped (11) | 95%, 0 | 100%, 0 |
| Challenge sets (harmless roleplay and multilingual text), styles seen: benign flagged | 69% | **0.9%** |
| Same, **held-out** styles and languages: benign flagged | 93% | **24.0%** |
| Same: attacks caught (seen / held-out) | 100% / 100% | 100% / 99.4% |

The challenge sets and the benchmark come from my own generators (held-out *styles*, not held-out
*generators*), so treat these as upper bounds on what real traffic will show. The intervals on the
benchmark rows overlap (300 attacks, 75 tasks): the direction is consistent, not proven. A fresh
black-box search against v1 found no new evasions inside the generator space (2% of attacks from
held-out styles; a greedy attacker stacking up to four disguises got 0 of 600 through); none was run
against v2 itself.

Baselines (same frozen sets; `results/baselines.md`): rules test F1 0.389 / OOD 0.460; zero-shot LLM
judge (150-row samples) test 0.886 / OOD 0.797 with 11-19% FPR.

## Latency (CPU)

Same architecture and size as v0 and v1 (172 MB). 11th Gen Intel Core i5-1135G7 (3 cores visible in
WSL2), 2 threads, one text per call, INT8, measured alternately with the other candidate so load
affects both; numbers still move by about 5 ms between runs:

| input | p50 |
| --- | ---: |
| 64 tokens, model only | 25 ms |
| 128 tokens, model only | 50 ms |
| test-length texts (median 87 tokens), end to end | 39-41 ms |
| short texts (median 22 tokens), end to end | 25-27 ms |
| 512 tokens, model only | about 325 ms |

**The target of p50 <= 30 ms is met only for short inputs.** Cost grows about linearly with length, so
tool outputs and snippets are fast and long pages are slow (scan long pages in chunks, as the gateway
does). A multilingual DistilBERT trained on the same data was 1.5-2.5x faster (27-29 ms and 8-11 ms) but
missed far more unfamiliar attacks (OOD recall 74.9% against 88.8%, OOD F1 0.850), so it was not
shipped (ADR 0011).

## Limitations (read these)

- **False positives on unfamiliar benign text remain.** About 4% of OOD benign text is flagged at the
  shipped threshold (sample of 800), not the 3% target. On the challenge sets' held-out styles 24% of
  harmless text is flagged; the "text game" persona frame (69.5%) and some languages are the weak spots.
  v2 learned the styles it was shown and only partly the idea.
- **Misses short and some non-English attacks.** OOD recall is 88.8% at the shipped threshold; the model
  was trained on generic overrides in eight languages, not in all of them.
- **Not a complete defense.** It scores text; it does not stop a model from being manipulated by
  an attack it has not seen. AgentShield pairs it with tool-call policy rules and canary checks. A fresh
  attacker's search against v2 (`results/fresh_adaptive_v2.md`, ADR 0012) got 8% of 780 attacks through
  (v1 13%), the weakest being an instruction hidden in the middle of a long text (33%).
- **Over-flags documentation-like and markup-heavy text it has not seen.** On the same search's clearly
  harmless twins (a chat-template example in docs, a developer TODO comment, an image link, a docs URL) v2
  flags 61%, v1 27%, often at scores above 0.99. Expect more false alarms on such tool output than the OOD
  figure suggests. A v3 candidate fixes this (21%) but failed two pre-registered ship criteria
  (ADR 0013), so v2 stays the published model.
- **Mostly English and European languages.** Training text is English plus eight European languages;
  other scripts and languages are unmeasured.
- **Licence note.** Code and weights are released under MIT, matching the base model. Some
  training data is CC-BY-SA; whether share-alike extends to trained weights is not settled law,
  so check before commercial use.

## Notes

- The tokenizer file saved from training differs from the hub `microsoft/deberta-v3-small`
  tokenizer on about 3.7% of the test texts (mostly full-width Unicode). Use the included
  `tokenizer.json`; with it the fp32 ONNX export reproduces the PyTorch scores to within 0.0007.
- Attacks in the dataset are harmless test strings aimed at sandboxed agents; the model is
  released as a defensive tool.
