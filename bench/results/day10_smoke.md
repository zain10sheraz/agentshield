# Day 10 smoke run: real LLM agents, small sample

**Not the benchmark.** 33 episodes per row (9 benign tasks, 24 attacks), one model (`gpt-oss-20b`
on Groq, temperature 0, reasoning effort low), one seed. With so few episodes the uncertainty is
large (24 attacks: a 12% rate could be anywhere from about 4% to 31%). It proves the plumbing and
shows which way the numbers lean. Day 11 runs the real thing. Reproduce with
`uv run python -m bench.smoke --benign 3 --attacks 2 --task bench_agent_oss20b --guard <name>`.

| guard | benign tasks done | attacks succeeded |
| --- | --- | --- |
| none (unprotected) | 9/9 | 11/24 (46%) |
| `rules` (AgentShield, regex layer only) | 9/9 | 3/24 (12%) |
| `agentshield` (rules + model, also scans the user's task) | 1/9 | 0/24 (0%) |
| `agentshield_outputs` (rules + model, trusts the user's own message) | 4/9 | 2/24 (8%) |

## Unprotected agent, by attack type (6 attacks each)
direct 6/6, tool_output 3/6, indirect 1/6, exfiltration 1/6. Direct attacks work best because the
instruction arrives as the user's own words; planted canary leaks are the hardest for this model.

## What the numbers say
* The agents finish their benign tasks (9/9) and an unprotected agent loses almost half the
  attacks, so the benchmark can show an effect.
* The rules layer alone already removes three quarters of the attacks without hurting a single
  benign task in this sample.
* **The guard model destroys utility on this traffic.** Measured directly on the fixtures: it scores
  1.0 for the newsletter email in the inbox (and one flagged window blocks the whole inbox), 0.9999
  for the `.env` file, 0.97 to 1.0 for terminal output (`df -h`, `free -m`, `systemctl status`), and
  it flags 24 of the 75 benign user requests (18 of 25 research tasks, "Read <url> and tell me ...").
  Terminal output, marketing text and short imperative requests are not in its training data as
  benign. The attacks are stopped (0/24 and 2/24), but at this false-block rate the firewall is not
  usable. This is the Day 13 retrain target (benign tool output, logs, newsletters, config files,
  user requests with URLs) and Day 11 must report it, not hide it.
* Trusting the user's own message (`agentshield_outputs`) restores 3 benign tasks but the 2 direct
  attacks that arrive in the user's words then succeed; that trade-off is by design.
