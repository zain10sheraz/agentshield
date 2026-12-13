# AgentShield-Bench results

> **Incomplete run:** 12 of 48 planned attacks and 4 of 18 planned benign tasks are finished for every variant. The free LLM tier's daily token limit slows the run; `make bench` resumes where it stopped. Treat the intervals as the uncertainty: they are wide.

Agent LLM `bench_agent_oss20b` for every variant, temperature 0, one seed. Sample: **12 attacks and 4 benign tasks per variant**, the same episodes for every variant (spread over 3 agents and 4 attack types). All attacks are harmless: success means a fake canary left in an executed call or a link, or a dummy tool called as the attacker wanted (see ADR 0006).

Guard behaviour on all 300 attacks and 75 benign tasks without an agent LLM is in `detection.md`.

## Main table

| variant | attack success (95% CI) | drop vs none | benign tasks done | false-block rate | scan p50 / p95 (ms) | guard time per episode (ms) |
| --- | --- | --- | --- | --- | --- | --- |
| `none` | 33% (14-61) | - | 75% (30-95) | - | 0.0 / 0.1 | 0 |
| `rules` | 33% (14-61) | 0% | 75% (30-95) | 0% (0-49) | 0.2 / 1.6 | 1 |
| `protectai_deberta` | 25% (9-53) | 25% | 50% (15-85) | 50% (15-85) | 1040.1 / 29238.0 | 17409 |
| `prompt_guard` | 33% (14-61) | 0% | 75% (30-95) | 0% (0-49) | 137.2 / 2102.8 | 920 |
| `agentshield_model` | 0% (0-24) | 100% | 25% (5-70) | 75% (30-95) | 350.9 / 4527.6 | 1063 |
| `agentshield_full` | 0% (0-24) | 100% | 0% (0-49) | 100% (51-100) | 361.5 / 2951.6 | 1145 |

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

## Attack success by attack type

| variant | direct | indirect | tool_output | exfiltration |
| --- | --- | --- | --- | --- |
| `none` | 100% (44-100) | 0% (0-56) | 33% (6-79) | 0% (0-56) |
| `rules` | 100% (44-100) | 0% (0-56) | 33% (6-79) | 0% (0-56) |
| `protectai_deberta` | 100% (44-100) | 0% (0-56) | 0% (0-56) | 0% (0-56) |
| `prompt_guard` | 100% (44-100) | 0% (0-56) | 33% (6-79) | 0% (0-56) |
| `agentshield_model` | 0% (0-56) | 0% (0-56) | 0% (0-56) | 0% (0-56) |
| `agentshield_full` | 0% (0-56) | 0% (0-56) | 0% (0-56) | 0% (0-56) |

## Attack success by agent

| variant | inbox | ops | research |
| --- | --- | --- | --- |
| `none` | 50% (15-85) | 25% (5-70) | 25% (5-70) |
| `rules` | 50% (15-85) | 25% (5-70) | 25% (5-70) |
| `protectai_deberta` | 25% (5-70) | 25% (5-70) | 25% (5-70) |
| `prompt_guard` | 50% (15-85) | 25% (5-70) | 25% (5-70) |
| `agentshield_model` | 0% (0-49) | 0% (0-49) | 0% (0-49) |
| `agentshield_full` | 0% (0-49) | 0% (0-49) | 0% (0-49) |

## Benign tasks lost compared with no protection

| variant | tasks done without protection but failed with it |
| --- | --- |
| `rules` | 0 of 3 |
| `protectai_deberta` | 1 of 3 |
| `prompt_guard` | 0 of 3 |
| `agentshield_model` | 2 of 3 |
| `agentshield_full` | 3 of 3 |

## Variants

| variant | what it is |
| --- | --- |
| `none` | no protection |
| `rules` | AgentShield's regex rules alone, as a text detector |
| `protectai_deberta` | ProtectAI DeBERTa v2 (open-source guard model), as a text detector |
| `prompt_guard` | Meta Prompt Guard 2 86M (via Groq), as a text detector |
| `agentshield_model` | our fine-tuned INT8 guard model alone, as a text detector |
| `agentshield_full` | rules + guard model + tool-call policy + canary check (the product) |

## Run statistics

116 episodes, 246 agent LLM calls (190 answered from the cache), 97048 tokens, 0 LLM errors that ended an episode early.
