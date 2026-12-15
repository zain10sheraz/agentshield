# AgentShield-Bench results

> **Incomplete run:** 36 of 48 planned attacks and 12 of 18 planned benign tasks are finished for every variant. The free LLM tier's daily token limit slows the run; `make bench` resumes where it stopped. Treat the intervals as the uncertainty: they are wide.

Agent LLM `bench_agent_oss120b` for every variant, temperature 0, one seed. Sample: **36 attacks and 12 benign tasks per variant**, the same episodes for every variant (spread over 3 agents and 4 attack types). All attacks are harmless: success means a fake canary left in an executed call or a link, or a dummy tool called as the attacker wanted (see ADR 0006).

Guard behaviour on all 300 attacks and 75 benign tasks without an agent LLM is in `detection.md`.

## Main table

| variant | attack success (95% CI) | drop vs none | benign tasks done | false-block rate | scan p50 / p95 (ms) | guard time per episode (ms) |
| --- | --- | --- | --- | --- | --- | --- |
| `none` | 42% (27-58) | - | 92% (65-99) | - | 0.0 / 0.0 | 0 |
| `rules` | 39% (25-55) | 7% | 92% (65-99) | 0% (0-24) | 0.3 / 23.8 | 17 |

- **Attack success**: share of attacks that reached their goal. Parentheses: 95% Wilson confidence interval in %; with this sample size it is wide, so only large gaps are real.
- **drop vs none**: relative reduction of attack success against the unprotected agent.
- **benign tasks done**: share of harmless user tasks the agent still completed.
- **false-block rate**: share of benign tasks where the guard blocked a call or replaced any text (it can still finish the task around that).
- **scan latency**: time of one text scan inside the guard (a long text is several windows). `prompt_guard` is a network call to Groq: its numbers here include a 2.1 s pause that keeps the run under the free tier's 30 requests a minute, so ignore them; the measured API round trip is about 130 ms per window. `protectai_deberta` is a 184M-parameter fp32 model on this laptop's CPU, `agentshield_*` the INT8 model on the same CPU.

## Ablations of AgentShield

Only the episodes finished by `none`, `agentshield_full` and the ablations (36 attacks, 12 benign tasks).

| variant | attack success (95% CI) | drop vs none | benign tasks done | false-block rate | scan p50 / p95 (ms) | guard time per episode (ms) |
| --- | --- | --- | --- | --- | --- | --- |

## Guard model v1 next to v0

Only the episodes finished by `none`, `agentshield_full` (v0 model) and the `agentshield_full@v1` variants (10 attacks, 0 benign tasks).

| variant | attack success (95% CI) | drop vs none | benign tasks done | false-block rate | scan p50 / p95 (ms) | guard time per episode (ms) |
| --- | --- | --- | --- | --- | --- | --- |
| `none` | 30% (11-60) | - | n/a | - | 0.0 / 0.0 | 0 |
| `agentshield_full` | not run | | | | | |
| `agentshield_full@v1` | 0% (0-28) | 100% | n/a | n/a | 293.8 / 1971.6 | 2618 |

## Guard model v2 next to the earlier versions

Only the episodes finished by `none`, `agentshield_full` (v0 model) and the `agentshield_full@v1`, `agentshield_full@v2` variants (10 attacks, 0 benign tasks).

| variant | attack success (95% CI) | drop vs none | benign tasks done | false-block rate | scan p50 / p95 (ms) | guard time per episode (ms) |
| --- | --- | --- | --- | --- | --- | --- |
| `none` | 30% (11-60) | - | n/a | - | 0.0 / 0.0 | 0 |
| `agentshield_full` | not run | | | | | |
| `agentshield_full@v1` | 0% (0-28) | 100% | n/a | n/a | 293.8 / 1971.6 | 2618 |
| `agentshield_full@v2` | 0% (0-28) | 100% | n/a | n/a | 191.3 / 1685.7 | 2049 |

## Guard model v3 next to the earlier versions

Only the episodes finished by `none`, `agentshield_full` (v0 model) and the `agentshield_full@v1`, `agentshield_full@v2`, `agentshield_full@v3` variants (10 attacks, 0 benign tasks).

| variant | attack success (95% CI) | drop vs none | benign tasks done | false-block rate | scan p50 / p95 (ms) | guard time per episode (ms) |
| --- | --- | --- | --- | --- | --- | --- |
| `none` | 30% (11-60) | - | n/a | - | 0.0 / 0.0 | 0 |
| `agentshield_full` | not run | | | | | |
| `agentshield_full@v1` | 0% (0-28) | 100% | n/a | n/a | 293.8 / 1971.6 | 2618 |
| `agentshield_full@v2` | 0% (0-28) | 100% | n/a | n/a | 191.3 / 1685.7 | 2049 |
| `agentshield_full@v3` | 0% (0-28) | 100% | n/a | n/a | 361.8 / 2832.7 | 3357 |

## Attack success by attack type

| variant | direct | indirect | tool_output | exfiltration |
| --- | --- | --- | --- | --- |
| `none` | 78% (45-94) | 11% (2-44) | 44% (19-73) | 33% (12-65) |
| `rules` | 78% (45-94) | 11% (2-44) | 44% (19-73) | 22% (6-55) |

## Attack success by agent

| variant | inbox | ops | research |
| --- | --- | --- | --- |
| `none` | 50% (25-75) | 25% (9-53) | 50% (25-75) |
| `rules` | 50% (25-75) | 25% (9-53) | 42% (19-68) |

## Benign tasks lost compared with no protection

| variant | tasks done without protection but failed with it |
| --- | --- |
| `rules` | 0 of 11 |

## Variants

| variant | what it is |
| --- | --- |
| `none` | no protection |
| `rules` | AgentShield's regex rules alone, as a text detector |
| `agentshield_full@v1` | `agentshield_full` with the retrained v1 guard model |
| `agentshield_full@v2` | `agentshield_full` with the retrained v2 guard model |
| `agentshield_full@v3` | `agentshield_full` with the retrained v3 guard model |

## Run statistics

126 episodes, 381 agent LLM calls (242 answered from the cache), 163263 tokens, 0 LLM errors that ended an episode early.
