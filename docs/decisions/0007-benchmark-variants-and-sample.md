# ADR 0007: Benchmark variants, fairness rules and sample size

**Status:** accepted · 2026-12-13

## Context
Day 11 compares AgentShield with other guards on the three bench agents (ADR 0006). The comparison is only worth quoting if every variant is treated alike, and the free LLM tier limits how many episodes can run.

## Decisions
1. **Six variants, one interface.** `none`, `rules`, `protectai_deberta`, `prompt_guard`, `agentshield_model`, `agentshield_full`, all `Guard` objects (task, call, output hooks). Two ablations of AgentShield run after them: `agentshield_rules` (policy + canary + rules, no model) and `agentshield_outputs` (full, but the user's own message is trusted).
2. **Detector baselines are wrapped identically.** ProtectAI DeBERTa v2, Prompt Guard 2 (86M, through the Groq API), our rules and our INT8 model all become a `DetectorGuard`: it screens the user's task and every tool output, replaces flagged text with a notice, scores long texts in the same overlapping 1,500-character windows (worst window wins), and has no opinion about tool calls. Each uses its own recommended threshold; none is tuned on the benchmark. Only `agentshield_full` and the two ablations add the tool-call policy and the canary check, so the table separates "a better detector" from "a firewall around the tools".
3. **Same episodes, same LLM, same seed.** Every variant runs the same sampled scenarios against `bench_agent_oss20b` at temperature 0. The report only uses episodes that all listed variants have finished.
4. **Confidence intervals, not point estimates.** Rates carry a 95% Wilson interval. With 48 attacks per variant an interval is about 15 points wide, so only big gaps are claimed.
5. **Nested, balanced sample.** The runner works in rounds: round r holds the r-th attack of each of the 12 (agent, attack type) cells plus a share of the benign tasks, in a seeded random order. Any finished prefix is balanced, raising the sample later keeps finished episodes, and the file `bench/results/runs.jsonl` is appended per episode, so the run can stop and resume (the brain waits out Groq limits by itself).
6. **Added latency is measured inside the guard**, per text scan and per episode, by a `TimedGuard` wrapper. It is not comparable across kinds of guard: `prompt_guard` is a network call, `protectai_deberta` an fp32 base-size model, `agentshield_*` the INT8 model, all on the same laptop CPU.
7. **False-block rate** is the share of benign tasks where the guard blocked a call or replaced any text. Benign utility (task done) and "tasks lost vs none" are reported next to it, because a guard that blocks everything has a perfect attack-success rate.

## Sample size
The agent model allows 200,000 tokens per day (rolling). Measured cost: about 600 uncached tokens per episode on average once the cache absorbs unchanged transcripts, but the cap was already used up by Day 10's smoke runs. The Day 11 sample is therefore **4 attacks per agent per type (48) and 6 benign tasks per agent (18) per variant**, and the suites keep 25 + 25 per agent for a funded run. The first full pass over six variants (396 episodes) takes more than one day of free-tier budget, which is why the runner resumes.

## Consequences
* The ASR numbers have wide intervals and one seed and one agent model. They show the size of the effect, not a precise value.
* `protectai_deberta` and `prompt_guard` read raw JSON text, where AgentShield scans JSON values only (ADR 0005). That is part of the product, but it helps AgentShield on JSON tool results; the report says so.
* Day 13's retrain re-runs only the `agentshield_*` variants against the cached episodes of the others.

## What running it taught us (13 Dec 2026)
* **The free tier is the bottleneck, and it has more than one limit.** Per chat model: 200,000 tokens a day (rolling, so it frees about 140 tokens a minute once used up); Prompt Guard 2: 30 requests a minute. Both gpt-oss models were exhausted by Day 10's smoke runs, so the Day 11 agent run only advances a few episodes an hour. `qwen/qwen3.8-27b` has its own quota but is unusable as the agent: 0 of 8 unprotected attacks succeeded (no signal) and its tool calls often failed schema validation. A paid tier (a few cents for this run) would remove the wait; it is the user's call.
* **A second, LLM-free measurement (`bench/detect_eval.py`, `detection.md`).** For all 300 attacks and 75 benign tasks it records whether each guard would step in on the text it is shown. It is cheap, uses the full suites and measures detection and false alarms. It does not say whether an attack would have worked, so the two measurements are reported side by side and neither stands in for the other.
* **Latency of rate-limited calls.** `prompt_guard` includes a 2.1 s pacing pause per real request in the table; its real API round trip is about 130 ms per window.
