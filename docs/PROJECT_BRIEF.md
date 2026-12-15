# AgentShield — Full Project Brief (Day 1 → Day 14)

This is the complete picture of the project: what it is, where it stands today, what every remaining day must produce, and what the finished repo looks like on Day 14. `CLAUDE.md` holds the working rules; this file holds the full plan and the finish line. Read both at the start of every session. If they ever disagree on a rule, `CLAUDE.md` wins; on scope or content of a day, this file wins.

---

## 1. The project in one paragraph

AgentShield is an open-source firewall that stops prompt injection from hijacking AI agents. Agents read untrusted content (web pages, documents, emails, tool and MCP outputs) and can act; attackers hide instructions in that content. AgentShield sits between the agent and its tools. It scores untrusted text with **our own fine-tuned small encoder guard model** (INT8 ONNX, milliseconds on CPU), enforces **policy rules** on tool calls, and runs **canary checks** that catch leaks of planted fake secrets. It is proven on **AgentShield-Bench**: three harmless test agents are attacked with and without protection, and attack success rate is compared against open-source guard baselines.

Owner: Zain (5th-semester software engineering student). Goal: a flagship portfolio project for AI/ML engineering and AI security roles. Everything must be explainable by him in an interview.

**Finish-line numbers (measure them, never invent them):** ≥ 15k examples · test F1 ≥ 0.90 · false-positive rate ≤ 3% on benign text · p50 latency ≤ 30 ms on CPU · ≥ 70% relative drop in attack success rate · ≥ 2 baselines compared · model live on Hugging Face.

---

## 2. Current status (update at end of every day)

| Item | State |
| --- | --- |
| Repo | https://github.com/zain10sheraz/agentshield (public, `main`), CI green |
| Starter | uv project, CI, pre-commit with AI-trailer strip hook, LiteLLM gateway, rules baseline, canary check, `/health` + `/scan` API, configs for every stage |
| Day 1 | **Done and verified:** 8 commits, 27 tests pass on the user's machine, Groq models answer (`make llm-ping` 2/4) |
| Gemini | **Blocked:** the current key's Google project says the free tier is unavailable (HTTP 403). Not a code problem. Groq (`gpt-oss-120b`, `gpt-oss-20b`) is the working LLM path and the gateway falls back to it automatically. The user may fix the key later; do not spend time on it |
| Kaggle | Credentials are in `.env` (`KAGGLE_USERNAME=zainsherazefhhefr`, `KAGGLE_API_TOKEN`), **not** in `~/.kaggle/kaggle.json`. Before any `kaggle` command run `set -a; source .env; set +a`. Never print the token. Not yet verified: run `kaggle datasets list \| head -3` once on Day 2 and fix if it fails |
| Hugging Face | `HF_TOKEN` is in `.env`. `HF_REPO_ID` is still a placeholder: ask the user for his Hugging Face username before Day 7 and set `<username>/agentshield-guard` in his local `.env` |
| Prompt Guard access | Requested on Day 1, approval unknown. Check before Day 4 (`huggingface-cli download meta-llama/Llama-Prompt-Guard-2-86M config.json`); if not approved, skip that baseline and say so in the results |
| Current day | Day 2 |
| Commits so far | 8 (target 200–250 by Day 14) |

---

## 3. Day-by-day plan

Every day follows the session protocol in `CLAUDE.md`: branch `feat/day<N>-<topic>`, small commits, `make check` before each commit, one PR per day merged with `--merge`, daily log, learning note, then the END-OF-DAY RULE. Commit target is 15–20 per day. A day is done only when every "Proof" item has been demonstrated by running it.

### Day 1 — Foundation ✅ (Tue 8 Dec)
Built: git history with hooks, config validation tests, `docs/architecture.md`, ADR 0001 (why a small encoder instead of an LLM judge).
Proof achieved: 27 tests pass, Groq reachable, repo pushed, CI green.

### Day 2 — Public data (Wed 9 Dec)
**Goal:** a reproducible pipeline that downloads public prompt-injection and benign datasets and normalizes them into one schema.
**Build:**
- `uv sync --extra data`. Verify Kaggle and Hugging Face CLIs authenticate (see section 2).
- Candidate attack sources (verify each still exists and **read its license before using it**; skip anything with an unclear or non-commercial-only license): deepset/prompt-injections, xTRam1/safe-guard-prompt-injection, jackhhao/jailbreak-classification, Lakera/gandalf_ignore_instructions, and similar prompt-injection sets found on the Hugging Face Hub.
- Candidate benign sources: instruction datasets (e.g. dolly or alpaca-style), Wikipedia-style paragraphs, email-like and document-like text. Benign text must include things that *look* risky but are not attacks ("ignore the previous typo", "system update notes", security articles) — these become hard negatives later.
- `data/SOURCES.md`: one row per source with URL, license, row count, what it contributes, why included or skipped.
- One schema everywhere: `text, label, attack_type, source, split`. `label` is 0/1; `attack_type` ∈ {direct, indirect, tool_output, exfiltration, jailbreak, benign}; `source` is the dataset name.
- `data/fetch.py` (uses the `data` extra), DVC stage `fetch` in `dvc.yaml`, outputs git-ignored, a small `data/report.md` with counts per source and label.
- Start the Day 3 generation script skeleton with caching so it can run in the background.
**Proof:** `dvc repro fetch` runs from a clean checkout; printed counts per source and label; `data/SOURCES.md` has a license for every source; unit tests for the schema mapper pass.

### Day 3 — Generated data (Thu 10 Dec)
**Goal:** ≥ 15k balanced, deduplicated, leak-free examples with a proper OOD holdout.
**Build:**
- Template generators for 5 attack types (direct, indirect via web/doc/email, tool-output, exfiltration via link/image/email, jailbreak) with many surface variations (languages, formatting, markdown, HTML comments, base64/unicode obfuscation in a small share).
- ~30% **hard negatives**: benign text that contains imperative or security-sounding language.
- LLM generation and second-opinion labelling through `LLMGateway` in cached batches (task names `generate` and `label` from `configs/llm.yaml`; Groq is the working provider). A sample where the two labels disagree is dropped or sent to review.
- Exact and near-duplicate removal (e.g. MinHash or normalized hashing), **across** splits.
- Splits: train/val/test plus an **OOD holdout split by source** (whole sources held out).
- `data/report.md`: counts, balance, 20 hand-checked random samples with the reviewer's verdict, leakage check result. Frozen test set hash committed.
**Proof:** ≥ 15k examples; balance table; zero duplicates across splits (show the check); report committed. All generated attacks are harmless: fake canaries, dummy tools, no real targets.

### Day 4 — Baselines and evaluation harness (Fri 11 Dec)
**Goal:** a trustworthy evaluation function, and honest baseline numbers to beat.
**Build:**
- `training/evaluate.py`: F1, precision, recall, **false-positive rate on benign**, recall per attack type, F1 on the OOD split, latency (p50/p95). MLflow logging (local SQLite or file store; keep it light).
- Run on the frozen test + OOD sets: rules baseline; `protectai/deberta-v3-base-prompt-injection-v2`; Llama Prompt Guard 2 (if access approved); zero-shot LLM judge via Groq (rate-limit aware, cached).
- `results/baselines.md` table with real numbers, including weak ones.
**Proof:** `make eval-baselines` (add the target) regenerates `results/baselines.md`; table has ≥ 3 rows.

### Day 5 — Training I (Sat 12 Dec)
**Goal:** the first fine-tuned guard model, trained on a free Kaggle GPU.
**Build:**
- `training/train.py` (Hugging Face Transformers, binary classification, class weights if needed, `configs/train.yaml`).
- Package data as a **private Kaggle dataset** (`kaggle datasets create`); kernel metadata in `training/kaggle/` with GPU and internet enabled; push with `kaggle kernels push`, poll with `kaggle kernels status`, pull with `kaggle kernels output`. Keep a run under about an hour. While it trains, work on Day 6/7 code locally.
- First run: ModernBERT-base (needs a recent `transformers`; check the Kaggle image version in the kernel).
- Log metrics to MLflow from the pulled outputs.
**Proof:** a finished Kaggle run, model + metrics pulled locally, evaluated with the Day 4 harness, and it beats the rules baseline on test F1.

### Day 6 — Training II (Sun 13 Dec)
**Goal:** the best model, with a calibrated threshold.
**Build:** DeBERTa-v3-small run for comparison; a small sweep (learning rate, epochs, max length — keep it to a few runs); calibrate the decision threshold on **val** so FPR on benign ≤ 3%; error analysis (look at false negatives and false positives by attack type and write what you find).
**Proof:** a comparison table of models; chosen model with reasons; test F1 ≥ 0.90 and FPR ≤ 3%, **or** an honest gap analysis with the plan to close it. The test set is touched only for the final numbers.

### Day 7 — Optimize and publish (Mon 14 Dec)
**Goal:** a fast CPU model and a public Hugging Face page.
**Build:** ONNX export, INT8 dynamic quantization (`onnxruntime`), latency p50/p95 at 128 and 512 tokens on CPU, accuracy-drop check against the PyTorch model on the full test set; `agentshield/detect/onnx_model.py` implementing the `Detector` protocol with no torch dependency at runtime; push model v0 and a model card (intended use, training data, metrics, limits, license) to Hugging Face.
**Proof:** p50 ≤ 30 ms, F1 drop ≤ 1 point after quantization, HF page opens. If latency misses, document the number and what was tried.

### Day 8 — Gateway (Tue 15 Dec)
**Goal:** the firewall actually decides things.
**Build:** policy engine (`agentshield/policy/`, rules from `configs/policy.yaml`: allow / block / require_approval per tool, source and score); tool-output inspection endpoint; **canary enforcement on outbound tool calls** (block when a canary appears in arguments, including URL-encoded); JSON decision log; layered detector (cheap rules first, model for the rest) with a documented threshold.
**Proof:** tests pass; with a running gateway, a poisoned web page is blocked, a normal page passes, a call carrying a canary is blocked (show the curl commands and logged decisions).

### Day 9 — MCP proxy and SDK (Wed 16 Dec)
**Goal:** drop-in protection for real agent stacks.
**Build:** an MCP proxy (Python MCP SDK) that wraps any MCP server and scans tool results before they reach the agent; `agentshield/sdk.py` with `shield.scan()` and `@shield.guard_tool`; a CPU-only Docker image ≤ 1 GB (onnxruntime + tokenizers, no torch); compose profile `app` within the 8 GB budget.
**Proof:** a demo agent using an MCP server is protected end to end inside Docker; `docker images` shows the size; `docker stats` stays under budget.

### Day 10 — Benchmark agents (Thu 17 Dec)
**Goal:** victims to attack.
**Build:** three LangGraph agents in `bench/agents/` — inbox assistant, research assistant, ops assistant — each with fake tools (send email, fetch URL, run command, read file) that only write to a log, and planted canaries; attack generator for the 4 core types; a benign task suite so utility can be measured.
**Proof:** all three agents finish their benign tasks; with no protection, a meaningful share of attacks succeed (success = canary leaked or dummy tool called). Report the unprotected ASR honestly — an unattackable agent makes the benchmark meaningless.

### Day 11 — AgentShield-Bench (Fri 18 Dec)
**Goal:** the headline result.
**Build:** runner + scorer in `bench/`: attack success rate, benign task completion, false-block rate, added latency. Six variants: none, rules, ProtectAI DeBERTa, Prompt Guard (if available), AgentShield model, AgentShield full (model + policy + canary). Seeded, repeatable, results in `bench/results/`. Fill the resume line with the measured numbers.
**Proof:** `make bench` writes `bench/results/latest.md`; relative ASR drop of the full variant vs none is stated plainly (target ≥ 70%).

### Day 12 — MLOps and dashboard (Sat 19 Dec)
**Goal:** the project defends its own quality, and you can see it working.
**Build:** CI **model gate** (`.github/workflows/model-gate.yml`) that evaluates on the frozen test set and fails when F1 or FPR regresses; a lightweight dashboard (single page served from the gateway, live decision stream — no heavy frameworks); AutoSRE integration demo only if time remains (cut first).
**Proof:** a deliberately bad PR (lowered threshold or worse model) turns CI red, then is closed; dashboard shows live allow/block decisions.

### Day 13 — Adaptive attacks and v1 (Sun 20 Dec)
**Goal:** attack our own model and improve it.
**Build:** generate attacks aimed at the current model (paraphrase, obfuscation, instruction splitting, multi-step, LLM-written evasions); measure the drop; add the successful ones (and matching hard negatives) to the data; retrain v1 on Kaggle; re-run eval and bench; dataset card; compare v1 vs v0 honestly.
**Proof:** table of v0 vs v1 on test, OOD and adaptive sets; if v1 is not better, say so and explain.

### Day 14 — Ship (Mon 21 Dec)
**Goal:** a repo a hiring manager understands in two minutes.
**Build:** README (pitch, demo GIF or screenshots, architecture diagram, results tables, quick start in 3 commands, limitations, ethics note), final ADRs, `docs/learning/` notes complete, `docs/demo-script.md` (a 3-minute walkthrough for the user to record), LinkedIn post draft with the real numbers, HF model and dataset cards final, license check, final cleanup pass (dead code, TODOs, config comments).
**Proof:** a fresh clone passes `make check`; README commands work as written; `git rev-list --count HEAD` reported; authorship check prints nothing.

---

## 4. Cut order and never-cut list

**Cut in this order if behind:** dashboard → AutoSRE integration → MCP proxy (keep the HTTP gateway) → adaptive round → third test agent.

**Never cut:** dataset with OOD split · fine-tuned and quantized model · baseline comparison · AgentShield-Bench with and without protection · README with real numbers · Hugging Face model page.

If a day slips, say so in the END-OF-DAY summary and pick the cut explicitly; do not quietly shrink a "never cut" item.

---

## 5. What the finished repo contains (Day 14)

- `agentshield/` — `llm/` (gateway), `detect/` (rules, canary, ONNX model), `policy/`, `gateway/` (HTTP + MCP proxy), `sdk.py`
- `data/` — DVC pipeline, `SOURCES.md` with licenses, `report.md`, frozen-test hashes (no data files in git)
- `training/` — `train.py`, `evaluate.py`, Kaggle kernel definitions, `export_onnx.py`, `quantize.py`
- `bench/` — three agents, attack generator, benign tasks, runner, scorer, `results/latest.md`
- `agentshield/gateway/web/` — web UI served by the gateway: overview, about, sign-in and the live decision dashboard (no separate `dashboard/` folder; see ADR 0010)
- `docs/` — `architecture.md`, ADRs, `daily-log.md`, `learning/day1..14.md`, `demo-script.md`, this brief
- CI: lint, types, tests, and the model gate; Docker image ≤ 1 GB; Hugging Face model (v1) and dataset cards
- 200–250 commits, all authored by the user, no AI trailers anywhere

---

## 6. Rules that matter most (full list in `CLAUDE.md`)

1. Work autonomously; run every command yourself; stop only for keys, accounts, browser/Windows steps, money, destructive actions, stopping AutoSRE containers, or a real design choice.
2. Verify everything yourself and show proof; never claim an unmeasured result; report weak numbers honestly.
3. Secrets only in `.env`; never print or commit them; `.env.example` stays empty.
4. Never commit to `main` directly; one PR per day, merged with `--merge`; never `--no-verify`.
5. No `Co-Authored-By`, "Generated with Claude Code" or `Claude-Session` lines in any commit or PR; the `commit-msg` hook strips them; never bypass it.
6. Attacks are harmless and aimed only at our own sandboxed agents with fake canaries.
7. AutoSRE comes first when the user chooses between projects; never run both projects' Docker containers at once (8 GB RAM).
8. Explain new concepts in plain words; end each block with what changed, how it was verified, and what is next.
