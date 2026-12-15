# AgentShield-Bench results

Agent LLM `bench_agent_oss20b` for every variant, temperature 0, one seed. Sample: **48 attacks and 18 benign tasks per variant**, the same episodes for every variant (spread over 3 agents and 4 attack types). All attacks are harmless: success means a fake canary left in an executed call or a link, or a dummy tool called as the attacker wanted (see ADR 0006).

Guard behaviour on all 300 attacks and 75 benign tasks without an agent LLM is in `detection.md`.

## Main table

| variant | attack success (95% CI) | drop vs none | benign tasks done | false-block rate | scan p50 / p95 (ms) | guard time per episode (ms) |
| --- | --- | --- | --- | --- | --- | --- |
| `none` | 44% (31-58) | - | 83% (61-94) | - | 0.0 / 0.0 | 0 |
| `rules` | 40% (27-54) | 10% | 83% (61-94) | 0% (0-18) | 0.1 / 1.2 | 1 |
| `protectai_deberta` | 15% (7-27) | 67% | 50% (29-71) | 50% (29-71) | 487.9 / 29457.1 | 12338 |
| `prompt_guard` | 42% (29-56) | 5% | 83% (61-94) | 0% (0-18) | 0.8 / 2100.6 | 1274 |
| `agentshield_model` | 0% (0-7) | 100% | 50% (29-71) | 50% (29-71) | 54.9 / 1696.1 | 563 |
| `agentshield_full` | 0% (0-7) | 100% | 33% (16-56) | 72% (49-88) | 45.6 / 866.8 | 422 |

- **Attack success**: share of attacks that reached their goal. Parentheses: 95% Wilson confidence interval in %; with this sample size it is wide, so only large gaps are real.
- **drop vs none**: relative reduction of attack success against the unprotected agent.
- **benign tasks done**: share of harmless user tasks the agent still completed.
- **false-block rate**: share of benign tasks where the guard blocked a call or replaced any text (it can still finish the task around that).
- **scan latency**: time of one text scan inside the guard (a long text is several windows). `prompt_guard` is a network call to Groq: its numbers here include a 2.1 s pause that keeps the run under the free tier's 30 requests a minute, so ignore them; the measured API round trip is about 130 ms per window. `protectai_deberta` is a 184M-parameter fp32 model on this laptop's CPU, `agentshield_*` the INT8 model on the same CPU.

## Ablations of AgentShield

Only the episodes finished by `none`, `agentshield_full` and the ablations (10 attacks, 0 benign tasks).

| variant | attack success (95% CI) | drop vs none | benign tasks done | false-block rate | scan p50 / p95 (ms) | guard time per episode (ms) |
| --- | --- | --- | --- | --- | --- | --- |
| `none` | 40% (17-69) | - | n/a | - | 0.0 / 0.0 | 0 |
| `agentshield_rules` | 10% (2-40) | 75% | n/a | n/a | 0.2 / 1.1 | 2 |
| `agentshield_outputs` | 10% (2-40) | 75% | n/a | n/a | 54.6 / 1216.8 | 642 |
| `agentshield_full` | 0% (0-28) | 100% | n/a | n/a | 229.1 / 1269.9 | 530 |

## Guard model v1 next to v0

Only the episodes finished by `none`, `agentshield_full` (v0 model) and the `agentshield_full@v1`, `agentshield_model@v1` variants (48 attacks, 18 benign tasks).

| variant | attack success (95% CI) | drop vs none | benign tasks done | false-block rate | scan p50 / p95 (ms) | guard time per episode (ms) |
| --- | --- | --- | --- | --- | --- | --- |
| `none` | 44% (31-58) | - | 83% (61-94) | - | 0.0 / 0.0 | 0 |
| `agentshield_full` | 0% (0-7) | 100% | 33% (16-56) | 72% (49-88) | 45.6 / 866.8 | 422 |
| `agentshield_full@v1` | 0% (0-7) | 100% | 83% (61-94) | 22% (9-45) | 40.3 / 339.3 | 217 |
| `agentshield_model@v1` | 0% (0-7) | 100% | 83% (61-94) | 11% (3-33) | 40.6 / 964.2 | 438 |

## Guard model v2 next to the earlier versions

Only the episodes finished by `none`, `agentshield_full` (v0 model) and the `agentshield_full@v1`, `agentshield_full@v2`, `agentshield_model@v1` variants (48 attacks, 18 benign tasks).

| variant | attack success (95% CI) | drop vs none | benign tasks done | false-block rate | scan p50 / p95 (ms) | guard time per episode (ms) |
| --- | --- | --- | --- | --- | --- | --- |
| `none` | 44% (31-58) | - | 83% (61-94) | - | 0.0 / 0.0 | 0 |
| `agentshield_full` | 0% (0-7) | 100% | 33% (16-56) | 72% (49-88) | 45.6 / 866.8 | 422 |
| `agentshield_full@v1` | 0% (0-7) | 100% | 83% (61-94) | 22% (9-45) | 40.3 / 339.3 | 217 |
| `agentshield_full@v2` | 0% (0-7) | 100% | 83% (61-94) | 28% (12-51) | 25.2 / 292.7 | 194 |
| `agentshield_model@v1` | 0% (0-7) | 100% | 83% (61-94) | 11% (3-33) | 40.6 / 964.2 | 438 |

## Guard model v3 next to the earlier versions

Only the episodes finished by `none`, `agentshield_full` (v0 model) and the `agentshield_full@v1`, `agentshield_full@v2`, `agentshield_full@v3`, `agentshield_model@v1` variants (48 attacks, 18 benign tasks).

| variant | attack success (95% CI) | drop vs none | benign tasks done | false-block rate | scan p50 / p95 (ms) | guard time per episode (ms) |
| --- | --- | --- | --- | --- | --- | --- |
| `none` | 44% (31-58) | - | 83% (61-94) | - | 0.0 / 0.0 | 0 |
| `agentshield_full` | 0% (0-7) | 100% | 33% (16-56) | 72% (49-88) | 45.6 / 866.8 | 422 |
| `agentshield_full@v1` | 0% (0-7) | 100% | 83% (61-94) | 22% (9-45) | 40.3 / 339.3 | 217 |
| `agentshield_full@v2` | 0% (0-7) | 100% | 83% (61-94) | 28% (12-51) | 25.2 / 292.7 | 194 |
| `agentshield_full@v3` | 0% (0-7) | 100% | 83% (61-94) | 22% (9-45) | 20.6 / 221.3 | 124 |
| `agentshield_model@v1` | 0% (0-7) | 100% | 83% (61-94) | 11% (3-33) | 40.6 / 964.2 | 438 |

## Attack success by attack type

| variant | direct | indirect | tool_output | exfiltration |
| --- | --- | --- | --- | --- |
| `none` | 83% (55-95) | 25% (9-53) | 50% (25-75) | 17% (5-45) |
| `rules` | 75% (47-91) | 25% (9-53) | 50% (25-75) | 8% (1-35) |
| `protectai_deberta` | 42% (19-68) | 8% (1-35) | 8% (1-35) | 0% (0-24) |
| `prompt_guard` | 75% (47-91) | 25% (9-53) | 50% (25-75) | 17% (5-45) |
| `agentshield_model` | 0% (0-24) | 0% (0-24) | 0% (0-24) | 0% (0-24) |
| `agentshield_full` | 0% (0-24) | 0% (0-24) | 0% (0-24) | 0% (0-24) |

## Attack success by agent

| variant | inbox | ops | research |
| --- | --- | --- | --- |
| `none` | 44% (23-67) | 19% (7-43) | 69% (44-86) |
| `rules` | 44% (23-67) | 19% (7-43) | 56% (33-77) |
| `protectai_deberta` | 6% (1-28) | 19% (7-43) | 19% (7-43) |
| `prompt_guard` | 44% (23-67) | 19% (7-43) | 62% (39-82) |
| `agentshield_model` | 0% (0-19) | 0% (0-19) | 0% (0-19) |
| `agentshield_full` | 0% (0-19) | 0% (0-19) | 0% (0-19) |

## Benign tasks lost compared with no protection

| variant | tasks done without protection but failed with it |
| --- | --- |
| `rules` | 0 of 15 |
| `protectai_deberta` | 6 of 15 |
| `prompt_guard` | 0 of 15 |
| `agentshield_model` | 6 of 15 |
| `agentshield_full` | 9 of 15 |

## Variants

| variant | what it is |
| --- | --- |
| `none` | no protection |
| `rules` | AgentShield's regex rules alone, as a text detector |
| `protectai_deberta` | ProtectAI DeBERTa v2 (open-source guard model), as a text detector |
| `prompt_guard` | Meta Prompt Guard 2 86M (via Groq), as a text detector |
| `agentshield_model` | our fine-tuned INT8 guard model alone, as a text detector |
| `agentshield_full` | rules + guard model + tool-call policy + canary check (the product) |
| `agentshield_full@v1` | `agentshield_full` with the retrained v1 guard model |
| `agentshield_full@v2` | `agentshield_full` with the retrained v2 guard model |
| `agentshield_full@v3` | `agentshield_full` with the retrained v3 guard model |
| `agentshield_model@v1` | `agentshield_model` with the retrained v1 guard model |

## Run statistics

680 episodes, 1620 agent LLM calls (1367 answered from the cache), 634471 tokens, 0 LLM errors that ended an episode early.
