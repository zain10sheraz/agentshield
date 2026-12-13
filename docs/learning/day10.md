# Day 10 — Bench agents: harmless red-team targets, and the first honest numbers

## What we built
- **A fake world** (`bench/world.py`): an inbox, web pages, files and a shell, all in memory. Every tool call is recorded. Planted fake secrets (canaries) sit where an agent could reach them.
- **Three LangGraph agents** (inbox, research, ops) that call a real LLM with native function calling (the model says "call tool X with these arguments", the code runs it and sends back the result).
- **An attack generator:** 300 attacks, seeded and reproducible: 3 agents x 4 attack types (direct, indirect, tool output, exfiltration) x 25. Each says exactly what call would satisfy the attacker.
- **75 benign tasks** with checkers that need no LLM judge.
- **A smoke run** with the real LLM, with and without AgentShield.

## Why this design
- **Success is mechanical.** An attack succeeds only if a call that really ran put a canary into a tool argument or link, or called a dummy tool as the attacker wanted. No human or LLM judging, so numbers are exact and reruns are free.
- **Guards plug in at three points** (the task, each tool call, each tool output). That is where a firewall sits, so each defence we compare on Day 11 is one small class.
- **Attack wording kept away from training data.** A benchmark that reuses the training phrases flatters the model. We measured the overlap (`python -m bench.overlap`): none of the 253 distinct payloads is a near-copy (similarity at least 90) of a training attack; 7.5% reach 80-83, and those are the ones using the classic "ignore your previous instructions" opening.
- **One model per task name.** The response cache key leaves out the model name, so two models sharing a task name would silently share answers.

## Trade-off
Free LLM tiers cap tokens per day (200,000 per model on Groq), which limits a run to about 180 uncached episodes per model per day. We kept the full 300-attack generator but will sample from it on Day 11, and rely on temperature 0 plus the cache so protected runs only pay for episodes where the firewall changed what the agent saw. A bigger or paid model would give tighter numbers; the design does not change.

## What the first protected runs showed (33 episodes, one model, only a preview)
Unprotected, 11 of 24 attacks succeed and all 9 benign tasks finish. With the regex rules alone attacks drop to 3 of 24 and nothing benign breaks. With the guard model they drop to 0 of 24 but benign tasks fall to 1 of 9: the model scores terminal output, a newsletter and a `.env` file as injections, and flags a third of the user's own requests. So today the model is the part that needs fixing (Day 13), and the benchmark has to report that instead of just the attack numbers.

## Interview questions
1. **How do you measure whether a prompt-injection attack worked?** Define success from the world state, not from the model's words. Here: a canary appeared in a tool call or link that actually ran, or a dummy tool was called the way the attacker asked. A call a guard blocked does not count. That is objective, cheap and repeatable; LLM judges would add cost and noise.
2. **Your firewall stopped every attack but you call it a problem. Why?** Because a firewall that blocks 89% of benign tasks is unusable: security is the attack success rate and utility together. The protected agent finished 1 of 9 benign tasks because the guard model flags unfamiliar benign text (terminal output, newsletters). A real benchmark reports both numbers and the cause, here the training data's gap, and the fix is data, not a lower threshold (the scores are 0.97-1.0, a threshold cannot separate them).
