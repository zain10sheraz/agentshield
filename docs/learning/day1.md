# Day 1: foundation

## What we built
- Checked the starter end to end: lint, types and tests pass, the `/scan` API answers, the pre-commit hooks run (including the one that strips AI attribution lines from commit messages).
- Added `tests/test_configs.py`: every YAML config must parse and match the shape later stages rely on.
- Wrote `docs/architecture.md` (runtime path, offline path, what exists today) and ADR 0001 (why a small fine-tuned encoder, not an LLM judge).

## Why this design
Every detector implements the same small interface (`Detector.scan(text, source) -> ScanResult`). The rules baseline, the ONNX guard model and the zero-shot LLM judge can then be swapped in the gateway and compared in the benchmark without changing any other code. The canary check is separate from the model on purpose: it catches a leak even when the model misses the injection.

## One trade-off
The rules baseline is weak. A paraphrased attack slips past regexes. We keep it anyway because it gives the fine-tuned model a floor to beat, and it is a free first layer in the gateway. The cost is a second code path to maintain.

## Two questions an interviewer might ask
**Why not just ask an LLM whether a text is a prompt injection?**
It is slow, costs an API call on every tool output, and the text being judged can contain instructions aimed at the judge itself. A small fine-tuned classifier answers in milliseconds on a CPU, never follows instructions in its input, and gives a score we can calibrate to a false-positive target. We still test an LLM judge as a baseline, so the choice is measured.

**Why test YAML config files?**
Training, data generation and the benchmark all read them. A bad indent fails late and confusingly, for example after a long Kaggle run has started. In the sister project a single extra dash in `llm.yaml` broke a command. A test turns that into an instant CI failure.
