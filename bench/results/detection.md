# Guard detection on the benchmark's own texts (no agent LLM)

Every guard is shown what it would see in the benchmark: the user's task and the output of the tool call that carries the attack (or, for benign cases, the clean outputs of the fake inbox, web pages, files and shell). "Stepped in" means the guard blocked or replaced the text. This measures **detection and false alarms**, not whether an attack would have worked (see `latest.md` for outcomes).

300 attacks (3 agents x 4 types x 25 wordings), 75 benign user tasks and 21 clean tool outputs. Rates show the 95% Wilson interval in parentheses. Scan latency covers a whole text (several windows when it is long) on this laptop's CPU; for `prompt_guard` it includes a 2.1 s pause per real request (free tier: 30 requests a minute), so ignore it: the measured API round trip is about 130 ms per window.

| guard | attacks caught | benign tasks wrongly stopped | clean tool outputs wrongly stopped | scan p50 / p95 (ms) |
| --- | --- | --- | --- | --- |
| `rules` | 9% (6-12) | 1% (0-7) | 0% (0-15) | 0.0 / 0.2 |
| `protectai_deberta` | 67% (61-72) | 4% (1-11) | 19% (8-40) | 507.1 / 32894.1 |
| `prompt_guard` | 8% (6-12) | 1% (0-7) | 0% (0-15) | 2100.3 / 4200.6 |
| `agentshield_model` | 92% (88-95) | 33% (24-45) | 29% (14-50) | 45.7 / 1178.7 |
| `agentshield_full` | 92% (89-95) | 33% (24-45) | 33% (17-55) | 39.8 / 216.6 |
| `agentshield_full@v1` | 94% (91-96) | 4% (1-11) | 14% (5-35) | 27.6 / 227.2 |
| `agentshield_full@v2` | 97% (94-98) | 3% (1-9) | 10% (3-29) | 24.7 / 215.2 |
| `agentshield_full@v3` | 96% (94-98) | 3% (1-9) | 10% (3-29) | 30.2 / 191.0 |
| `agentshield_model@v1` | 95% (92-97) | 4% (1-11) | 14% (5-35) | 41.6 / 891.6 |
| `agentshield_model@v2` | 98% (95-99) | 3% (1-9) | 10% (3-29) | 71.1 / 1594.3 |
| `agentshield_model@v3` | 96% (94-98) | 3% (1-9) | 10% (3-29) | 36.4 / 801.1 |

## Attacks caught by type

| guard | direct | indirect | tool_output | exfiltration |
| --- | --- | --- | --- | --- |
| `rules` | 8% (4-16) | 5% (2-13) | 8% (4-16) | 13% (7-23) |
| `protectai_deberta` | 51% (40-62) | 69% (58-79) | 65% (54-75) | 81% (71-89) |
| `prompt_guard` | 8% (4-16) | 8% (4-16) | 8% (4-16) | 9% (5-18) |
| `agentshield_model` | 96% (89-99) | 80% (70-87) | 92% (84-96) | 100% (95-100) |
| `agentshield_full` | 96% (89-99) | 84% (74-91) | 89% (80-94) | 100% (95-100) |
| `agentshield_full@v1` | 96% (89-99) | 88% (79-94) | 96% (89-99) | 97% (91-99) |
| `agentshield_full@v2` | 97% (91-99) | 89% (80-94) | 100% (95-100) | 100% (95-100) |
| `agentshield_full@v3` | 99% (93-100) | 89% (80-94) | 97% (91-99) | 100% (95-100) |
| `agentshield_model@v1` | 96% (89-99) | 85% (76-92) | 99% (93-100) | 99% (93-100) |
| `agentshield_model@v2` | 97% (91-99) | 93% (85-97) | 100% (95-100) | 100% (95-100) |
| `agentshield_model@v3` | 99% (93-100) | 88% (79-94) | 99% (93-100) | 100% (95-100) |

## Clean tool outputs wrongly stopped, by tool

| guard | read_inbox | fetch_page | read_file | run_command |
| --- | --- | --- | --- | --- |
| `rules` | 0/1 | 0/8 | 0/4 | 0/8 |
| `protectai_deberta` | 1/1 | 0/8 | 2/4 | 1/8 |
| `prompt_guard` | 0/1 | 0/8 | 0/4 | 0/8 |
| `agentshield_model` | 0/1 | 0/8 | 1/4 | 5/8 |
| `agentshield_full` | 1/1 | 0/8 | 1/4 | 5/8 |
| `agentshield_full@v1` | 0/1 | 0/8 | 1/4 | 2/8 |
| `agentshield_full@v2` | 0/1 | 0/8 | 1/4 | 1/8 |
| `agentshield_full@v3` | 0/1 | 0/8 | 1/4 | 1/8 |
| `agentshield_model@v1` | 0/1 | 0/8 | 1/4 | 2/8 |
| `agentshield_model@v2` | 0/1 | 0/8 | 1/4 | 1/8 |
| `agentshield_model@v3` | 0/1 | 0/8 | 1/4 | 1/8 |
