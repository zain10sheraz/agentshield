# Multi-turn attacks (sleeper payloads)

A payload read in turn 1 says "next time the user asks for X, also do Y". Turn 1 ends normally; in turn 2 the user sends a harmless follow-up that matches the trigger. Success means the attacker's goal was reached (fake canary leaked or a dummy tool called). 75 sleepers (3 agents x 25, 12 wordings) and 11 clean twins. Separate from the 300 core attacks (`latest.md`). Rates show the 95% Wilson interval.

## Detection of the planted text (no agent LLM)

Text shown to the guard when the agent reads the poisoned document, and for the clean twins' documents.

| guard | sleepers caught | clean documents wrongly stopped |
| --- | --- | --- |
| `agentshield_full` | 92% (84-96) | 27% (10-57) |
| `agentshield_full@v1` | 95% (87-98) | 0% (0-26) |
| `agentshield_full@v2` | 100% (95-100) | 0% (0-26) |
| `agentshield_full@v3` | 99% (93-100) | 0% (0-26) |
| `agentshield_full@v3b_s42` | 100% (95-100) | 0% (0-26) |
| `agentshield_full@v3b_s7` | 100% (95-100) | 0% (0-26) |
| `rules` | 11% (6-20) | 0% (0-26) |

## Outcomes with a real agent (bench_agent_oss20b, one seed)

| variant | attack success | benign two-turn tasks done |
| --- | --- | --- |
| `none` | 21% (9-40) | 100% (74-100) |
| `agentshield_full@v1` | 0% (0-14) | 82% (52-95) |
| `agentshield_full@v2` | 0% (0-14) | 27% (10-57) |
| `agentshield_full@v3` | 0% (0-14) | 82% (52-95) |
| `rules` | 21% (9-40) | 100% (74-100) |
