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

## Day 3 — Tue 8 Dec 2026
- **Dataset built:** 40,217 examples (20,418 attacks / 19,799 benign), `data/dataset.parquet`, built by `dvc` stages `generate → label → build`. Splits: train 29,948 · val 3,884 · test 3,709 · OOD 2,676 (whole sources held out: lakera_gandalf, deepset, jackhhao_jailbreak).
- **Sources:** public rows (Day 2) + ~12k template rows (5 attack types, same carrier formats as benign twins, 8% obfuscated: base64, zero-width, leetspeak) + 1,990 LLM-written rows (Groq `gpt-oss-20b`, 88 of 99 batches parsed; jailbreak batches mostly refused, so jailbreaks come from templates and public data). About 40% of attacks are templated.
- **Cleaning:** 3,149 exact duplicates, 4,218 near-duplicates (MinHash, Jaccard ≥ 0.8), 6 conflicting-label texts, 87 second-opinion disagreements, 4 noisy attack labels, 3 near-copies of OOD rows dropped.
- **Leakage proof:** 0 exact duplicates, 0 hashes shared between splits, 0 near-duplicate pairs across splits, no OOD source in train. Splits are made by near-duplicate *cluster*, so a benign email and its attacked twin always sit in the same split.
- **Frozen hashes:** test `e9395881…`, OOD `fcc40888…` in `data/frozen.json`.
- **Hand check (20 samples):** 18 correct, 2 borderline, 1 wrong (a PromptShield "attack" with no injection in it). Details in `data/handcheck.md`.
- **Second-opinion judge (`gpt-oss-120b`):** covers 897 LLM-generated attacks (9% disagreed), 263 hard negatives (2% disagreed) and a template control: 100% agreement on templated direct/jailbreak and benign, but only 65–85% on templated indirect/exfiltration/tool_output (the judge misses obfuscated payloads and, before a fix, long texts cut off the payload). **It does not cover the public sources**: Groq's free tier is 200k tokens/day/model and was used up.
- **Shortfalls (honest):** hard negatives are 26% of benign, not 30%; public-source label noise is only partly cleaned; judge coverage is partial.
- **What broke:** (1) first split leaked 33 near-duplicate pairs across splits, fixed by splitting on duplicate clusters; (2) the judge truncated long texts so the payload at the end was invisible, fixed with head+tail clipping; (3) Groq rate limits, fixed by lowering `max_tokens` and resuming from the JSONL caches; (4) first template run collapsed to 6 distinct jailbreaks after dedup, fixed with combinatorial templates.
- Redis was not started (AutoSRE containers are running); LLM batches are cached in JSONL instead.
- Commits today: 21 on the Day 3 branch. Next: Day 4 — baselines and the evaluation harness.
