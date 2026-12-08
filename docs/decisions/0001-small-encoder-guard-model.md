# ADR 0001: A small fine-tuned encoder as the guard model, not an LLM judge

**Status:** accepted · 2026-12-08

## Context
The gateway must scan every tool output before the agent sees it. An agent can make many tool calls per task, so the detector sits on the hot path.

Two options:
1. Ask an LLM "is this text a prompt injection?" for each output.
2. Fine-tune a small encoder (ModernBERT or DeBERTa-v3-small) as a classifier, then quantize it.

## Decision
Use a small fine-tuned encoder, exported to ONNX and INT8-quantized. Keep a zero-shot LLM judge only as a baseline in the benchmark.

## Reasons
- **Latency:** a quantized encoder should answer in tens of milliseconds on a CPU; an LLM call takes seconds and adds a network hop.
- **Cost and limits:** we run on free API tiers with rate limits. One LLM call per tool output would exhaust them and make the benchmark unrepeatable.
- **Runs anywhere:** the model needs no GPU and no API key, so it fits an 8 GB laptop and can be self-hosted.
- **A judge can itself be injected:** the text being judged may contain instructions aimed at the judge model. A classifier does not follow instructions.
- **Measurable:** a classifier gives a score we can calibrate to a target false-positive rate.

## Consequences
- We must build a good dataset, including hard negatives and an out-of-distribution split. Most of the work is here.
- A small encoder reasons less than an LLM and may miss novel attacks. We reduce the risk with defense in depth (policy rules and canary checks) and measure it with an adaptive-attack round on Day 13.
- We compare against the zero-shot LLM judge on Day 4, so the choice is tested rather than assumed.
