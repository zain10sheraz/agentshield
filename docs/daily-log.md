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
