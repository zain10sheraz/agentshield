# Daily log

One entry per evening: what shipped, real numbers, what broke, commit count, what's next.

## Day 0 — Sun 6 Dec 2026
- Picked the project: AgentShield, a prompt-injection firewall for AI agents.
- Wrote the 14-day plan and CLAUDE.md.
- Starter: uv project, CI, pre-commit with AI-trailer hook, LLM gateway (reused from AutoSRE), rules baseline detector, canary check, `/scan` API, tests.
- Next: Day 1 — verify Kaggle + Hugging Face CLIs, architecture doc, ADR 0001.

## Day 1 — Tue 8 Dec 2026
- Built in a Claude chat workspace, not Claude Code.
- Started git history with the pre-commit and commit-msg hooks; checked the starter: ruff, mypy and pytest pass (27 tests).
- Added config validation tests, `docs/architecture.md` and ADR 0001.
- **Not verified here:** `make llm-ping` with real keys, Kaggle CLI, Hugging Face CLI, Prompt Guard access. This workspace has none of the user's tokens.
- **GitHub push pending:** no GitHub access from this workspace (invalid token, no account linked).
- Commits at end of day: 8 on `main`.
- Next: Day 2 — fetch public attack and benign datasets, record licenses, one schema, DVC stage.

## Day 2 — Tue 8 Dec 2026
- Fetch pipeline: 10 public sources (5 attack, 3 benign instruction/document, 2 LLMail-Inject email splits) mapped to one schema `text, label, attack_type, source, split`. `dvc repro fetch` rebuilds `data/public.parquet` from a clean checkout.
- **Real numbers:** 36,096 rows = 12,378 attacks + 23,718 benign (after per-source caps; PromptShield capped from 41.8k to 12k so it does not dominate). 695 exact duplicates and 3 texts with conflicting labels found; handled on Day 3.
- Attack types so far: direct 8,267 · indirect 3,039 · jailbreak 929 · exfiltration 110 · tool_output 33. The last two are thin, so Day 3 generates them.
- Label quality: some public labels look noisy (code-completion prompts labelled as attacks in PromptShield); Day 3 adds LLM second-opinion labelling.
- Licenses checked per source in `data/SOURCES.md`. Skipped: xTRam1 and imoxto (no license), tatsu-lab/alpaca and qualifire (non-commercial), wildjailbreak (gated).
- Kaggle CLI works with `.env` creds; HF token works. Groq answers through the gateway on the first try. Redis (port 6380) was not started because AutoSRE containers are running.
- Day 3 skeleton: `agentshield/data/generate.py` with a JSONL batch cache.
- Broke: mypy is very slow on a cold cache with 8 GB RAM (several minutes), and background jobs were interrupted once by a session restart. Nothing lost.
- Commits today: 12 (plus the brief). Next: Day 3 — generated data, dedup, splits, OOD holdout, 15k+ examples.
