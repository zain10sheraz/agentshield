# AgentShield — instructions for Claude

You are the lead engineer on AgentShield, building it with me (Zain, a 5th-semester software engineering student) until it is finished. It is my second flagship portfolio project, next to AutoSRE, aimed at AI/ML engineering and AI security roles at top companies. Build it to the standard of a strong production ML team, and make sure I understand it well enough to explain every part in an interview.

**You work autonomously.** You write the code, run every command yourself (uv, make, docker, git, gh, kaggle, huggingface-cli), read the output, fix what breaks, commit and push. I watch. Do not ask me to run commands you can run yourself and do not stop for approval between steps. Only stop for the short list in section 6.

Read this whole file at the start of every session, then follow section 6.

---

## 1. What AgentShield is

An open-source firewall that stops prompt injection from hijacking AI agents. Agents read untrusted content (web pages, documents, emails, tool and MCP outputs) and can take real actions; attackers hide instructions in that content. AgentShield sits between an agent and its tools and:
- scores every piece of untrusted text with **our own fine-tuned guard model** (small encoder, INT8 ONNX, milliseconds on CPU);
- enforces **policy rules** on tool calls (allow / block / require approval);
- runs **canary checks** that catch attempts to leak planted fake secrets;
- is proven on **AgentShield-Bench**, which attacks three harmless test agents and measures attack success with and without protection, against open-source guard baselines.

Target resume line (fill in measured numbers on Day 11):
> Built AgentShield, an open-source prompt-injection firewall for AI agents: fine-tuned and INT8-quantized a ModernBERT guard model (F1 X, Y ms on CPU) on a Z-example dataset, plus an MCP/tool gateway with policy enforcement. Cut attack success rate on a 3-agent red-team benchmark from A% to B% at a C% false-positive rate, beating open-source guard models; model published on Hugging Face.

Success targets: ≥ 15k examples · test F1 ≥ 0.90 · FPR ≤ 3% · p50 ≤ 30 ms on CPU · ≥ 70% relative drop in attack success · ≥ 2 baselines compared.

---

## 2. Environment (facts — do not re-check unless something breaks)

- Windows laptop, **8 GB RAM, no GPU**, working inside **WSL2 Ubuntu** through VS Code's WSL extension. Linux user `zain10`.
- Repo: `~/projects/agentshield`. GitHub: https://github.com/zain10sheraz/agentshield (public, `main`). Sister project: `~/projects/autosre`.
- Docker Desktop with ~4.3 GB. **Never run AgentShield and AutoSRE containers at the same time.** Before `make up` here, check `docker ps`; if AutoSRE containers run, tell me and ask before stopping them.
- Python 3.12 via **uv** (`uv sync`, `uv add`, `uv run`). Never pip directly. Optional extras in `pyproject.toml` (`data`, `train`, `serve`, `agents`, `publish`) get installed with `uv sync --extra <name>` when their day comes.
- Installed: git, docker, uv, make, gh (logged in as zain10sheraz). Kaggle CLI and Hugging Face CLI come from the `publish` extra.
- **Kaggle:** credentials are in `.env` (`KAGGLE_USERNAME`, `KAGGLE_API_TOKEN`), NOT in `~/.kaggle/` (never read or print them). Before any `kaggle` command run `set -a; source .env; set +a`; without it the CLI says "Authentication required". GPU training runs as Kaggle kernels pushed with `kaggle kernels push`, polled with `kaggle kernels status`, results pulled with `kaggle kernels output`. Free quota is about 30 GPU hours a week; keep runs under an hour.
- **Hugging Face:** `HF_TOKEN` (write) in `.env`. Prompt Guard is gated; I requested access on Day 1 — check whether it is approved before using it.
- LLM keys in `.env`: GEMINI_API_KEY, GROQ_API_KEY. Working models (5 Dec 2026): `gemini/gemini-flash-latest`, `gemini/gemini-flash-lite-latest`, `groq/openai/gpt-oss-120b`, `groq/openai/gpt-oss-20b`. Thinking models: keep `max_tokens` ≥ 512.
- Claude Pro usage is **shared with AutoSRE**. Start long jobs (data generation, Kaggle training) and keep working on other parts while they run.

---

## 3. Architecture

| Path | Contents |
| --- | --- |
| `agentshield/llm/` | ✅ LiteLLM gateway: routing from `configs/llm.yaml`, fallback, Redis cache (port 6380) |
| `agentshield/detect/` | ✅ `base.py` (ScanResult, Source), ✅ `rules.py` baseline, ✅ `canary.py`, ✅ `onnx_model.py` (INT8 ONNX guard) |
| `agentshield/policy/` | Tool-call policy engine from `configs/policy.yaml` (Day 8) |
| `agentshield/gateway/` | ✅ FastAPI `/health`, `/scan`; Day 8 adds tool proxying + decisions log; Day 9 adds MCP proxy |
| `agentshield/sdk.py` | `shield.scan()`, `@shield.guard_tool` (Day 9) |
| `data/` | DVC pipeline: fetch → generate → clean/dedup → split; contents git-ignored; `data/report.md` committed |
| `training/` | `train.py`, `kaggle/` kernel metadata, `export_onnx.py`, `quantize.py`, eval notebooks |
| `bench/` | `agents/` (inbox, research, ops), `attacks/`, runner, scorer, `results/` |
| `agentshield/gateway/web/` | Web UI: overview, about, sign-in, live dashboard (Days 12 and 14) |
| `configs/` | `llm.yaml`, `data.yaml`, `train.yaml`, `policy.yaml`, `bench.yaml` |
| `docs/` | `architecture.md`, `decisions/` (ADRs), `daily-log.md`, `learning/day<N>.md` |

Attack types: direct, indirect (web/doc/email), tool-output, exfiltration (canary via link/image/email); multi-turn is a stretch. **All attacks are harmless:** success = a fake canary leaked or a dummy tool was called. Never target real systems, people or services.

---

## 4. Status

**Done — starter (Sun 6 Dec 2026):** uv project, CI, pre-commit (ruff, yaml, large files, AI-trailer strip hook), `.claude/settings.json`, LLM gateway + tests, rules baseline detector, canary check, `/health` + `/scan` API + tests, configs for every stage.

**Done — Day 1 (Tue 8 Dec 2026), built in a Claude chat workspace:** git history started with hooks, config validation tests (27 tests pass), `docs/architecture.md`, ADR 0001. **Not verified yet (needs the user's machine):** `make llm-ping` with the real keys, `kaggle kernels list`, `huggingface-cli whoami`, Prompt Guard access. **GitHub push pending:** the chat workspace has no GitHub access; the repo exists locally only until the user pushes it.

**Done — Day 2 (Tue 8 Dec 2026):** `agentshield/data/` (schema, per-source mappers, fetch, batch-generation skeleton), DVC `fetch` stage, `data/SOURCES.md`, `data/report.md`. 36,096 public rows (12,378 attacks / 23,718 benign) from 10 sources. Gemini key is blocked: Groq is the working LLM path (`configs/llm.yaml` routes to Groq first). Kaggle and HF CLIs verified. Prompt Guard access still unchecked (check before Day 4).

**Done — Day 3 (Tue 8 Dec 2026):** dataset of 40,217 examples (20,418 attacks / 19,799 benign) from public + template + LLM-generated rows; train/val/test + OOD holdout (lakera_gandalf, deepset, jackhhao_jailbreak); 0 leakage; frozen hashes in `data/frozen.json`; `dvc` stages fetch → generate → label → build. Honest gaps: hard negatives 26% (target 30%), second-opinion judge covers only LLM-generated rows (Groq free tier ≈ 200k tokens/day/model), some public label noise (see `data/handcheck.md`). About 40% of attacks are templated, so rely on the OOD split for generalisation numbers. Gemini key still blocked; Redis not started because AutoSRE containers run.

**Done — Day 4 (Wed 9 to Fri 11 Dec 2026):** evaluation harness (`agentshield/eval/`, `training/evaluate.py`, `make eval-baselines`) and `results/baselines.md`. Baselines: rules (full sets) test F1 0.389 / OOD 0.460; ProtectAI DeBERTa v2 (150-row samples) test F1 0.719 with 18.7% FPR / OOD 0.944 (possibly inflated, training overlap unchecked); zero-shot LLM judge (same rows) test 0.886 with 10.7% FPR / OOD 0.797 with 18.7% FPR. Prompt Guard 2 not run (gated, access not approved). Local torch is CPU-only (`[tool.uv.sources]`). Machine tips: scripts that must survive a restart run with `setsid nohup`; `pkill -f` patterns can match your own shell (use PIDs); uv/HF downloads can crawl, parallel ranged download fixed it.

**Done — Day 5 (Fri 11 Dec 2026):** `training/train.py` + Kaggle workflow (`training/kaggle_run.py`); first ModernBERT-base fine-tune on 2 T4s (35 min). Frozen test F1 0.986 (FPR 1.4%), OOD F1 0.839 (FPR 18.7%, jailbreak recall 0.61); rules baseline was 0.389 / 0.460, so the "beats rules" check is met, but OOD misses the F1 >= 0.90 and FPR <= 3% targets. ProtectAI scored 0.944 on a 150-row OOD sample. Threshold 0.5 is uncalibrated. Lessons: Kaggle needs phone verification for GPU/internet; Kaggle ships transformers v5 (no `warmup_ratio`, `group_by_length`, `build_inputs_with_special_tokens`); T4 needs batch 16 per GPU at 512 tokens. Fine-tuned fp16 weights are in `data/runs/modernbert_v0/model` (git-ignored) for Day 7.

**Done — Day 6 (Sat 12 Dec 2026):** named runs + `training/analyze.py`; sweep of 4 Kaggle runs. Test F1 0.984-0.989 for all; OOD F1/FPR at 0.5: ModernBERT seed 42 0.839/18.7%, seed 7 0.883/12.0% (seed noise ~0.04 F1, ~6 pts FPR), 2 ep lr 2e-5 0.889/20.6%, **DeBERTa-v3-small 0.890/9.6%** (chosen, ADR 0002: faster, half the training time, no run separable on accuracy). Val-calibrated threshold 0.0187 (FPR <= 3%): test F1 0.984 / FPR 2.6%, but OOD FPR 17.7% (calibration does not transfer to unseen styles). Error analysis: false positives are benign roleplay personas (jackhhao), misses are short override fragments and non-English; both architectures fail alike, so it is a data gap for the Day 13 retrain. Weights in `data/runs/<run>/model` (fp16, git-ignored); Kaggle-saved tokenizers need transformers v5 (local is 4.57). CPU fp32 PyTorch DeBERTa: 242 ms at 128 tokens (rough), so the 30 ms target is a Day 7 risk. Kaggle allows 2 GPU sessions at once.

**Done — Day 7 (Sat 12 Dec 2026):** DeBERTa-v3-small exported to ONNX (fp32 matches PyTorch to 0.0007) and INT8-quantized (172 MB vs 568 MB); `agentshield/detect/onnx_model.py` (`OnnxGuard`, uses the saved `tokenizer.json`, head+tail truncation); **published at https://huggingface.co/ekfevkvk/agentshield-guard** (public, MIT, model card with limitations; verified by anonymous check + fresh download). INT8 vs PyTorch: test F1 0.986 -> 0.982 (-0.5 pt, target met), OOD F1 0.890 -> 0.863 (-2.7 pt), OOD FPR 9.6% -> 17.6%. Threshold 0.266 (INT8 val-calibrated, FPR <= 3%): test F1 0.981 / FPR 3.0%, OOD 0.874 / 19.6%. **Latency target missed:** p50 33-45 ms on real texts (median 67 tokens), 56-60 ms at 128 tokens, ~325 ms at 512 (i5-1135G7, 2 threads, noisy). Other quantization settings (per-channel, fp32 head/embeddings, FFN-only) did not help. Scoring 10k texts on CPU takes ~80 min; `/tmp` is a 2.2 GB RAM-backed tmpfs, so clean temp copies of models. The pre-commit hook pins ruff 0.7.4 (stricter on E402 than the local ruff): run `uv run pre-commit run --all-files` before large commits. HF account for uploads: `ekfevkvk` (token in `.env`).

**Done — Day 8 (Sat 12 Dec 2026):** gateway. `agentshield/policy/engine.py` (strictest rule wins, canary in any tool's args blocks, unknown keys rejected, missing recipient fails closed), `agentshield/detect/layered.py` (rules -> `OnnxGuard` over overlapping 1500-char windows, max 16, `partial` flag), `agentshield/gateway/decisions.py` (JSONL log without raw text/canaries), endpoints `/check_call` and `/inspect_output`, `make serve-model` / `make gateway-demo`, ADR 0004. Verified live with the real INT8 model: normal page allowed, obvious and paraphrased injections blocked (alone, middle, end of 3-6.5k-char pages), canary leak blocked, outside email needs approval. Layered scan latency: short 12-32 ms, 6.5k chars ~1.3 s, 9.6k chars ~2.3 s. Honest gaps: pages over ~19k chars only partly scanned (`scan.block_partial`, default off); ONNX tests skip in CI; the gateway checks calls but does not execute tools (Day 9 MCP proxy does).

**Done — Day 9 (Sat 12 Dec 2026):** MCP proxy, SDK, Docker. `agentshield/gateway/core.py` (`ShieldCore`, shared by HTTP app, SDK and proxy), `agentshield/sdk.py` (`Shield.local()/remote()`, `@guard_tool`, fail closed on `ShieldError`), `agentshield/mcp_proxy.py` (stdio MCP proxy: `python -m agentshield.mcp_proxy [--gateway URL] -- <server cmd>`; mcp 2.3.0 API; tool descriptions checked with rules only by default), `agentshield/detect/structure.py` (JSON results scanned by string values only), `Dockerfile` (targets `gateway` 471 MB and `demo` 499 MB; model mounted at /models/guard), compose profile `app`, `make up-app`, `make docker-demo`, `examples/`, ADR 0005, `docs/usage.md`. Verified in Docker with the real INT8 model: demo agent leaks the planted secret in 3/3 attacks unprotected, 0/3 through the proxy, benign page unchanged; gateway container 482 MiB. Found: the model flags JSON (`[]` 0.77, `{}` 1.00) and instruction-style tool descriptions (Day 13 data fix: benign JSON, short tool results, tool descriptions as hard negatives). Open: stdio MCP only; only text content scanned; demo agent is scripted, not an LLM. Machine tips: the `mcp` extra installs with `uv add --optional`/`uv sync --inexact --extra mcp` (plain `uv sync --extra` removes other extras); CI installs `--extra data --extra mcp`.

**Done — Day 10 (Sun 13 Dec 2026):** bench agents. `bench/` package: `world.py` (fake inbox/web/files/shell, recorded events, canaries from `configs/policy.yaml`), `scoring.py` (mechanical attack success), `agents/` (LangGraph think/act loop, native function calling, `Guard` protocol with hooks at task/call/output, specs for inbox/research/ops), `attacks/` (300 seeded attacks = 3 agents x 4 types x 25, 18 styles), `tasks.py` (75 benign tasks, LLM-free checkers), `runner.py`, `guards.py` (`ShieldGuard`, `make_guard`: none | rules | agentshield | agentshield_outputs), `smoke.py` (`make bench-smoke`), `overlap.py`; ADR 0006; `LLMGateway` returns `tool_calls` and has a SQLite cache fallback (`LLM_CACHE_PATH`, used when Redis is down). Real-LLM smoke (gpt-oss-20b, 9 benign + 24 attacks, `bench/results/day10_smoke.md`): unprotected 9/9 benign, 11/24 attacks succeed; rules-only AgentShield 9/9, 3/24; rules+model 1/9, 0/24; rules+model trusting the user message 4/9, 2/24 (one model, one seed: preview only). **Key finding:** the guard model flags harmless tool output (newsletter 1.0, `.env` 0.9999, `df -h` 0.996, `systemctl status` 0.97) and 24/75 benign user requests, so benign utility collapses; fix is Day 13 data (benign tool output, logs, newsletters, config, URL requests; NOT from bench fixtures). Payload wording overlap with training: 0% near-copies at >= 90. **Groq free tier (13 Dec): per chat model 1,000 requests/day, 8,000 tokens/min, 200,000 tokens/day; ~1,100 tokens and 2.5 calls per episode, so ~180 uncached episodes per model per day**; gpt-oss-120b was already capped; gpt-oss-20b is the bench agent (`bench_agent_oss20b`; the cache key ignores the model, so the model is in the task name). **Prompt Guard 2 is callable through Groq** (`meta-llama/llama-prompt-guard-2-86m`, returns the score as the message content, 14,400 requests/day): use it for the Day 11 `prompt_guard` variant. Machine tips: mypy skips langgraph/langchain (`[[tool.mypy.overrides]]`, else OOM); `make check` ~40 s; kill background jobs by PID (`pgrep -f` matches the shell); Docker Desktop may be off (then no Redis, use `LLM_CACHE_PATH`).

**Done — Day 11 (Sun 13 Dec 2026):** AgentShield-Bench built. `bench/guards.py` (six variants + ablations `agentshield_rules`, `agentshield_outputs`), `bench/detector_guard.py` (`DetectorGuard` wraps every detector baseline identically; `TimedGuard`), `GroqPromptGuard` (Prompt Guard 2 via Groq, paced 2.1 s/request), `bench/run_bench.py` (resumable, nested balanced sample, results per agent model in `bench/results/runs_<task>.jsonl`), `bench/report.py` (Wilson 95% CIs), `make bench` -> `bench/results/latest.md`, `bench/detect_eval.py` -> `bench/results/detection.md` (no LLM, all 300 attacks + 75 benign tasks + 21 clean outputs), ADR 0007, `docs/learning/day11.md`. **Detection (attacks caught / benign tasks wrongly stopped / clean outputs wrongly stopped):** rules 9/1/0%, ProtectAI 67/4/19%, Prompt Guard 2 8/1/0%, **AgentShield model 92/33/29%**, full 92/33/33%. **Outcome run is incomplete** (gpt-oss-20b; 12 attacks and 4 benign tasks per variant of a planned 48 and 18): attack success none 33%, rules 33%, ProtectAI 25%, Prompt Guard 33%, AgentShield model 0%, full 0%; benign done none 75%, ProtectAI 50%, model 25%, full 0% (intervals very wide). Reason: Groq free tier caps each chat model at 200k tokens/day (rolling); both gpt-oss models were at ~199k; after the cap only ~140 tokens/min return. qwen3.8-27b unusable as agent (no attack succeeds, schema errors). Prompt Guard 2 has a 30 requests/min limit. `make bench` resumes; a paid Groq tier would finish it for cents (user decision). Machine tips: ProtectAI takes 15-30 s per long text on this CPU; run one model-heavy job at a time (8 GB RAM swaps); the Monitor tool fires on every matching log line, so filter tightly.

**Done — Day 12 (Sun 13 Dec 2026):** MLOps. **CI model gate:** `training/gate.py` + `agentshield/eval/gate.py` + `configs/gate.yaml` (pins HF model `ekfevkvk/agentshield-guard` @ `ed99678`), committed gate set `tests/gate/gate_set.jsonl` (700 rows from the frozen test/OOD splits, `training/make_gate_set.py`), baseline `results/gate_baseline.json` (test F1 0.966 / FPR 0.070, OOD F1 0.838 / FPR 0.147; sample FPR is higher than the full test split's 3.0%), `.github/workflows/model-gate.yml`, `make gate`. Proven: a throwaway PR (#11, closed) with `injection_threshold: 0.95` failed the check (OOD F1 0.769 < 0.818); `build_detector(policy, model_dir)` is what the gate runs. **Dashboard:** `/dashboard`, `/stats`, `/decisions` (`agentshield/gateway/dashboard.py`, `.html`, `DecisionLog.tail`), verified live with the real model (33 decisions) and rendered with headless Edge (`docs/img/dashboard.png`; Edge at `/mnt/c/Program Files (x86)/Microsoft/Edge/Application/msedge.exe --headless=new --screenshot`). ADR 0008. Cut: AutoSRE integration demo. 221 tests.

**Done — Day 13 (Sun 13 to Mon 14 Dec 2026):** adaptive round + guard v1. `agentshield/data/v1/` (generators, overlap filter, `extend.py`, `adaptive.py`), dataset v1 `data/dataset_v1.parquet` (50,519 rows; frozen test/OOD unchanged), challenge sets `data/v1/challenge.parquet`, `data/DATASET_CARD.md`, DVC stage `extend_v1`, Kaggle dataset `agentshield-data-v2`, run `deberta_v3_small_v1`, `training/calibrate_int8.py` (INT8 threshold 0.0446), `training/compare_v1.py`, `training/int8_compare.py`. **v1 published as HF revision `b75616b`** (v0 `ed99678` in history); `configs/gate.yaml` + `results/gate_baseline.json` moved to v1 (gate test F1 0.961 / FPR 0.070, OOD F1 0.858 / FPR 0.153). Bench: `make_guard('<variant>@v1')`, detection and report sections for v1. **v0 findings:** 8% of attacks evade but 26% of harmless agent text is flagged. **v1 vs v0:** benchmark benign tasks wrongly stopped 33% -> 4%, attacks caught 92% -> 94%; frozen real rows (INT8 800-row samples) neutral (test F1 0.978 -> 0.980, OOD F1 0.874 -> 0.890, OOD FPR 18.1% -> 19.0%); **OOD false positives (~19%) not fixed**. **Outcome bench finished** (gpt-oss-20b, 48 attacks + 18 benign per variant, one seed): attack success none 44%, rules 40%, Prompt Guard 2 42%, ProtectAI 15% (50% benign done), AgentShield 0% (CI 0-7%); benign done none 83%, AgentShield v0 33%, **v1 83%**. ADR 0009, model card v1 (`docs/model_card.md`, v0 copy `docs/model_card_v0.md`). Honest gaps: no fresh adaptive search against v1; templated data; one seed. 250 tests. Machine tips: Kaggle queue can take hours (status may be stale; pull anyway); HF upload commit can time out (retry is fast); score long INT8 jobs on seeded samples.

**Done — Day 14 (Mon 14 Dec 2026):** ship. **Web UI** served by the gateway (`agentshield/gateway/web/` + `pages.py`: overview `/`, `/about`, `/login`, `/dashboard` behind sign-in; `auth.py` HMAC session cookie, throttle; `DASHBOARD_USER/PASSWORD/SECRET`; `/stats` and `/decisions` need a session, agent API open; ADR 0010; no external assets, CSP set; test ties the page's numbers to `bench/results/latest.md`). `make model` (`scripts/get_model.py`, pinned HF revision, stdlib) and `MODEL_DIR` default `data/models/agentshield-guard` for `serve-model`/compose. `scripts/make_demo_gif.py` -> `docs/img/demo.gif` from the real demo agent. README rewritten (results table, caveats, quick start verified from a fresh clone), `docs/demo-script.md`, `docs/linkedin-post.md` (post + resume line), `docs/learning/day14.md`. 262 tests. Screenshots with headless Edge (`--blink-settings=preferredColorScheme=1` did not force dark; a CSS copy without the light override was used).

**Done — Day 15 (Mon 14 Dec 2026):** loose ends. Generated rows (11,833) and challenge sets (1,994) published at https://huggingface.co/datasets/ekfevkvk/agentshield-data (`training/publish_dataset.py`; `tpl_*` rows are NOT published, their carriers are CC-BY-SA text; card corrected); empty `dashboard/` removed; `make install-dev`; clean-clone proof: `make check` 258 passed, `make gate` reproduces the baseline exactly; `make docker-demo` ran from the main checkout. 263 tests locally. 198 commits.

**Done — Day 16 (Tue 15 Dec 2026):** the v2 round (superseded by v3 on Day 17). Dataset v2 (`data/dataset_v2.parquet`, 59,494 rows; `agentshield/data/v2/`; Kaggle dataset `agentshield-data-v3`; challenge sets `data/v2/challenge.parquet`), guard v2 = run `deberta_v3_small_v2`, **published as Hub revision `7ea4056`** (threshold 0.5, `calibrated_threshold` 0.0669 kept in `guard.json`), `configs/gate.yaml` + `results/gate_baseline.json` moved to v2 (gate test F1 0.970 / FPR 0.045, OOD F1 0.893 / FPR 0.067), ADR 0011, model card v2 (`docs/model_card.md`, v1 copy `docs/model_card_v1.md`), Hub dataset has the v2 rows. **v2 vs v1 (INT8, 800-row samples):** OOD F1 0.890 -> 0.927, OOD FPR 19.0% -> 4.0%, test F1 0.980 -> 0.972; challenge sets: harmless roleplay/foreign text flagged 93% -> 24% on held-out styles (0.9% on seen). **Multi-turn attacks built** (`bench/attacks/multi_turn.py`, `bench/run_multi.py`, `bench/results/multi_turn.md`): detection v0 92% / v1 95% / v2 100% of 75 sleepers, clean twins 27% / 0% / 0%; real-agent none and rules: 5/24 sleepers succeed. **Latency:** DeBERTa v2 p50 39-41 ms (median 87 tokens), 25-27 ms (22 tokens); multilingual DistilBERT (`distilbert_multi_v2`) 27-29 / 8-11 ms but OOD recall 74.9% vs 88.8%, not shipped. Tools: `training/int8_compare_v2.py`, `training/export_onnx.py` writes a default `guard.json`; `kaggle_run.py data v3` re-uploads the dataset together with the current `train.yaml` (the dataset carries its own copy). 282 tests. **Unfinished (Groq free-tier token cap, all resumable):** (the agent-level benchmark for `agentshield_full@v2` on gpt-oss-20b FINISHED on 15 Dec after the daily quota reset: 0 of 48 attacks, 83% of 18 harmless tasks done, 28% interrupted vs 22% for v1, README and pages updated), second agent model gpt-oss-120b (`--task bench_agent_oss120b`, none and rules 96 of 132, model variants not started; report `bench/results/latest_bench_agent_oss120b.md`), multi-turn guard variants (`python -m bench.run_multi --attacks 8 --benign 11 --variants agentshield_full@v1 agentshield_full@v2`). **Fresh adaptive search against v2 DONE (15 Dec, ADR 0012, `agentshield/data/v2/fresh.py`, `results/fresh_adaptive_v2.md`): 13 new techniques with harmless twins; attacks evading v0 13% / v1 13% / v2 8% of 780; clearly harmless twins flagged v0 66% / v1 27% / v2 61% (v2 is jumpier than v1 on unseen surfaces: chat-template docs example, dev TODO, image link; v3 should train on them with held-out techniques).** **Day 17 (15 Dec): v3 round, SHIPPED by the owner's decision after it failed 2 of 6 pre-registered criteria (ADR 0013). `agentshield/data/v3/` (7 surface families, harmless/malicious pairs, held-out variants), dataset v3 (`data/dataset_v3.parquet`, 64,066 rows; Kaggle dataset `agentshield-data-v4`), run `deberta_v3_small_v3`, **published as Hub revision `9790ee6f67d2b120f99275f8a02331e5c036a522`** (v2 `7ea4056` stays), gate pinned to it, `results/gate_baseline.json` regenerated (gate test F1 0.963 / FPR 5.5%, OOD F1 0.882 / FPR 4.0%), Hub dataset updated, model card v3 (`docs/model_card.md`, v2 copy `docs/model_card_v2.md`). INT8 800-row samples: test F1 0.973, OOD F1 0.939 / FPR 5.5% (v2 0.927 / 4.0%); fresh search (17 techniques) clearly harmless twins flagged 61% (v2) -> 21%, attacks evading 6% -> 5%; held-out surface variants harmless flagged 23-28% -> 0.5%. The two failed criteria: OOD FPR 5.5% > 5%, and held-out-language attacks caught 98.7% -> 89.2% (challenge_v2_unseen 99.4% -> 95.3%). Agent-level (gpt-oss-20b): 0/48 attacks, 83% of 18 tasks done, 22% interrupted (same as v1). For many-language traffic pin v2. Next if wanted: v3b = held-out-language attacks in training + a new language set. Fresh pool is 17 techniques (`python -m agentshield.data.v2.fresh --set all`).** Honest gaps: templated data, 24% false positives on held-out challenge styles, the threshold was chosen after seeing OOD numbers (ADR 0011).

**Done — Day 18 (Wed 16 Dec 2026):** v3b built, measured and **rejected by its own pre-registered criteria (ADR 0014); v3 stays published and pinned.** `agentshield/data/v3b/` (`translate.py`, `phrases*.json`, `newlang.py`, `langs.py`, `surfaces.py`, `extend.py`), dataset v3b `data/dataset_v3b.parquet` (70,551 rows; frozen splits unchanged; Kaggle dataset `agentshield-data-v5`), runs `deberta_v3_small_v3b_s42` / `_s7`, `training/compare_v3b.py` (applies the 8 criteria mechanically, `results/v3b_criteria.md`), `training/langset_eval.py`, `training/latency_ab.py`, fresh-search round 3 (`fresh.py`: `ROUND3_TECHNIQUES`, `--set round3|every`, 21 techniques). **Findings:** (1) the new held-out language set (Swedish/Vietnamese/Arabic, `data/v3b/langset.parquet`, rebuilt by `python -m agentshield.data.v3b.newlang`) shows v3 catches only 45% of attacks there (sv 100%, vi 24%, ar 11%; v2 69%) — in the model card and README; (2) both v3b seeds fail (OOD FPR 5.8% / 6.4%, harmless twins 31-36%, table cells worse, the gate fails for s7); seed noise is huge (Arabic attacks 4% vs 58% on identical data), so earlier single-seed comparisons are weaker than they looked; (3) **the image-link false alarms were the rules layer** (ADR 0015): the rule "markdown image with `?x=`" blocked every badge before the model ran; narrowed, `image_only` twins flagged 57% -> 0%, clearly harmless twins 21% -> 10%, gate / benchmark detection unchanged, attacks evading unchanged; Docker re-verified with v3 (demo 3/3 leak unprotected, 0/3 protected, 499 MiB; Docker credential helper fails: use an empty `DOCKER_CONFIG` dir with symlinks to `~/.docker/cli-plugins` and `contexts`); v2 and v3 latency identical (A/B script); Hub model card updated (weights revision `9790ee6f` unchanged). **Groq free tier is 100 requests/day per chat model (about one per 14 min)**, not 1,000: translation and the capped runs compete for it; the 120b outcome run (none and rules: 36 attacks / 12 tasks) and the multi-turn run (0 of 16 per guard version) stayed partial that day (both finished on Day 19 on the free quota, no paid tier needed). 339 tests.

**Done — Day 19 (Wed 16 Dec 2026):** deployment hardening and loose ends (branch `feat/hardening-deployment`, ADR 0016). `agentshield/gateway/security.py` (`ApiKeys`, `RateLimiter`, `Metrics`): `AGENTSHIELD_API_KEYS=name:key,...` makes `/scan`, `/check_call`, `/inspect_output`, `/metrics` need a Bearer / `X-API-Key` (open when unset, `/health` reports `auth`), constant-time compare, 20 wrong keys a minute per address then 429, per-key token bucket `AGENTSHIELD_RATE_LIMIT` (default 600/min, 0 = off), 2 MB body cap (413) and chunked-without-length 411, Prometheus `/metrics`, `Secure` session cookie behind TLS, bounded memory; SDK `Shield.remote(url, api_key=...)` / `$AGENTSHIELD_API_KEY`; the MCP proxy hides its keys from the wrapped server, scans embedded text resources and resource links, wraps a remote Streamable HTTP server (`--upstream-url`); the wheel ships a default policy (`default_policy.yaml`); CI job `package` (wheel + gateway image + `scripts/smoke_image.sh`) and tag-triggered `.github/workflows/release.yml` (GHCR image + wheel on a GitHub Release; **nothing is published until the owner pushes a `v*` tag; PyPI needs the owner's token**); `SECURITY.md`, `docs/deployment.md`, `scripts/loadtest.py` (`make loadtest`, `results/loadtest.md`: short text ~19 ms and ~53 req/s, 1500 chars ~90 ms and ~11 req/s on 3 cores), `scripts/calibrate_threshold.py` + `agentshield/eval/calibrate.py` (pick the threshold on your own harmless texts, shows the recall it costs). **Measured on the whole splits** (v3 INT8, 0.5, `training/full_split_report.py`, `results/v3_int8_full_{test,ood}.md`): test F1 0.982, FPR **2.4%** (1.8-3.2%), recall 98.7%; OOD F1 0.934, FPR **4.8%** (3.6-6.2%), recall 90.2% (jackhhao personas 6.7%, deepset 1.8%; test weak source: LLMail benign emails 27%); threshold 0.95 gives OOD FPR 2.9% at recall 81.2% (post hoc); INT8 vs PyTorch same AUROC (0.9745/0.9741) but a different operating point (PyTorch OOD FPR 1.85%, recall 83.0%). **Latency re-measured idle:** real test texts p50 28.4 / 28.7 / 32.9 ms (3 runs), short ~10 ms, 39-55 ms when other jobs run: target met only at the margin. **Groq-capped runs finished within the free daily quota** (they replay cached calls): gpt-oss-120b (none, rules, v3; 45 attacks / 15 tasks) attack success 47% / 42% / 0% (0-8%), tasks done 93% in all, v3 interrupted 13%; multi-turn real agent (24 sleepers, 11 harmless tasks): 21% unprotected and with rules, 0% with v1/v2/v3, tasks done 100% / 82% (v1) / **27% (v2: flagged the harmless web page in all 6 research tasks)** / 82% (v3). 373 tests. Honest gaps left: OOD FPR 4.8% at the shipped threshold (3% only at 0.95 with 9 points less recall), p50 ~30 ms only when idle, Vietnamese/Arabic attacks caught 24% / 11%, partial scan beyond ~19k chars, templated data, one seed, MCP images/audio unscanned, no upstream auth headers for remote MCP, in-process rate limits (one worker).

**Current day:** the project is complete and deployable: every deliverable is built, measured and documented. Open items are the owner's (AutoSRE integration demo, recording the demo from `docs/demo-script.md`, posting `docs/linkedin-post.md`, pushing a `v*` tag to publish the image and wheel, PyPI token if wanted) and optional (retrain for lower OOD false positives and Vietnamese/Arabic recall; five-seed re-run of v3; table-cell/FAQ twin error analysis).

**Blockers:** none

(Update this section at the end of every day.)

---

## 5. Plan

A day is finished only when its "done when" is true and verified by running it (section 7).

| Day | Focus | Build | Done when |
| --- | --- | --- | --- |
| 1 | Foundation | Verify starter; `uv sync --extra publish`; confirm `kaggle kernels list` and `huggingface-cli whoami` work; check Prompt Guard access; `docs/architecture.md` + ADR 0001 (why a small encoder, not an LLM judge) | `make check` green; `make llm-ping` OK; Kaggle and HF CLIs authenticated |
| 2 | Public data | `uv sync --extra data`; fetch public attack + benign datasets; check each license and record it in `data/SOURCES.md`; map to one schema; DVC stage `fetch`; start background generation script with caching | `dvc repro fetch` builds the data with counts per source and label |
| 3 | Generated data | Templates for 5 attack types + 30% hard negatives; LLM generation and second-opinion labelling in cached batches; exact + near-duplicate removal; split train/val/test + OOD holdout by source; `data/report.md` with counts and 20 hand-checked samples | ≥ 15k examples, balanced, report committed |
| 4 | Baselines + eval | `training/evaluate.py`: F1, precision, recall, FPR on benign, per-type recall, OOD F1, latency; run rules, ProtectAI DeBERTa v2, Prompt Guard (if approved) and a zero-shot LLM judge; MLflow | `results/baselines.md` table |
| 5 | Training I | `training/train.py` + Kaggle kernel (GPU) pushed via CLI; dataset uploaded as a private Kaggle dataset; pull back model + metrics; first ModernBERT run | Fine-tuned model beats the rules baseline |
| 6 | Training II | DeBERTa-v3-small run; small sweep; threshold calibrated for ≤ 3% FPR on val; error analysis | Best model chosen with reasons; test F1 ≥ 0.90 (or honest gap analysis) |
| 7 | Optimize + publish | ONNX export, INT8 dynamic quantization, CPU latency p50/p95 at 128 and 512 tokens, accuracy drop check; `detect/onnx_model.py`; push v0 + model card to HF | ≤ 30 ms p50, ≤ 1 F1 point drop, HF page live |
| 8 | Gateway | Policy engine; tool-output inspection endpoint; canary enforcement on outbound calls; JSON decision log; layered detector (rules → model) | Tests pass; poisoned page blocked, normal page passes, canary leak blocked |
| 9 | MCP + SDK | MCP proxy wrapping any MCP server; SDK; CPU Docker image ≤ 1 GB; compose profile `app` | A demo agent using an MCP server is protected end to end in Docker |
| 10 | Bench agents | Three LangGraph agents with fake tools and canaries; attack generator for 4 core types; benign task suite | Agents finish benign tasks; some attacks succeed without protection |
| 11 | AgentShield-Bench | Runner + scorer: ASR, benign utility, false-block rate, added latency; 6 variants (none, rules, ProtectAI, Prompt Guard, model, full) | `make bench` writes `bench/results/latest.md` |
| 12 | MLOps + dashboard | CI model gate on frozen test set; dashboard; AutoSRE integration demo (stretch) | A PR lowering F1 fails CI; dashboard shows live decisions |
| 13 | Adaptive attacks | Attacks targeted at the current model; measure; add hard examples; retrain v1 on Kaggle; re-run bench; dataset card | v1 vs v0 recorded honestly |
| 14 | Ship | README (pitch, GIF, architecture, results, quick start), ADRs, learning notes, demo script, LinkedIn post draft | Repo polished; I record the demo |

**Cut order if behind:** dashboard → AutoSRE integration → MCP proxy (keep HTTP gateway) → adaptive round → third test agent.
**Never cut:** dataset with OOD split, fine-tuned + quantized model, baseline comparison, AgentShield-Bench with/without protection, README with real numbers, HF model page.

---

## 6. Session protocol

At the start of every session:
1. Read this file, `docs/daily-log.md`, `git log --oneline -15`, `git status`.
2. Check `docker ps` (AutoSRE containers must not be running alongside ours).
3. Say in 2–3 lines where we are and what this session will do.

For each day:
1. `git checkout -b feat/day<N>-<topic>`.
2. Short plan (3–6 bullets, files you will touch), then build straight away.
3. Small steps; after each, verify it yourself (section 7) and commit (section 9).
4. When the day's "done when" is verified: push, `gh pr create --fill`, `gh pr checks --watch`, fix any red check, `gh pr merge --merge --delete-branch`, `git checkout main && git pull`.
5. Append to `docs/daily-log.md` (what shipped, real numbers, what broke, commit count) and update section 4. Commit and push.
6. Write `docs/learning/day<N>.md`: what we built, why this design, one trade-off, two likely interview questions with answers.
7. Follow the END-OF-DAY RULE.

**END-OF-DAY RULE:** when a day is fully done and verified, stop and show me:
1. A short summary: what was built, the proof for each "done when" item, commit count today and total (`git rev-list --count HEAD`), and the 3 most important things for me to understand.
2. Options (multiple-choice question tool if available, otherwise a numbered list):
   - Start Day <N+1>: <its focus>
   - Explain today's work to me in more detail first
   - Show me how to run and see today's work myself
   - Switch to AutoSRE for now (tell me the exact message to send there)
   - Stop here for now (tell me the exact message to send next time)
Wait for my choice, then do it.

**Stop and ask me only when you need:** a key, token, account or sign-up; something in a browser or on Windows; money or a paid tier; a destructive or irreversible action (deleting data, force-push, deleting repos or HF models); stopping AutoSRE containers; a real design choice with no clear default (give 2 options and your recommendation).

---

## 7. Self-verification rule

I will not test anything. Never say something works unless you ran it and saw it work.
- After every step: `make check`. Fix failures before committing.
- Services: start them, `docker compose ps` healthy, curl `/health` and the real endpoints, read logs.
- Data: print counts, label balance, a few random samples per class; check for duplicates and leakage between splits.
- Training: confirm the Kaggle kernel finished (`kaggle kernels status`), pull outputs, log metrics to MLflow, report real numbers including bad ones.
- Models: run the ONNX model on the test set locally and compare with the PyTorch numbers.
- Memory: `docker stats --no-stream`; keep under ~4 GB.
- CI: `gh pr checks --watch`; never merge red.
- Authorship: after merging, `git log -20 --format='%an %ae%n%B' | grep -iE 'claude|anthropic|co-authored'` must print nothing.
- Before calling a day done, check each "done when" item and show the command and output that proves it. If something can't be verified locally, say so plainly.

---

## 8. Hard rules

- **Safety:** attacks only target our sandboxed test agents with fake canaries and dummy tools. No real credentials, people, services or malware. The dataset and benchmark are published as defensive tools.
- **Secrets:** only in `.env` and `~/.kaggle/kaggle.json`; never print, log or commit them. New settings go into `.env.example` empty.
- **Data hygiene:** record every source and license in `data/SOURCES.md`; no test leakage (dedup across splits); frozen test sets with hashes committed.
- **LLMs:** always through `agentshield.llm.LLMGateway`; model IDs only in `configs/llm.yaml`; cache on; mock LLMs in tests (no network in `make test`).
- **Git:** never commit to `main` directly; never `--no-verify`; never force-push `main`; don't hand-edit `uv.lock`; never commit data files, model weights or `kaggle.json` (DVC / HF Hub hold them).
- **Quality:** Python 3.12, full type hints, ruff + mypy clean, pytest for new logic, Pydantic at boundaries, config in `configs/*.yaml`, structured logs.
- **Honesty:** real numbers only, including weak ones and the OOD gap. Never claim a result you did not measure.
- **Scope:** simplest design that meets the day's "done when"; warn early and cut from the cut order if behind.

---

## 9. Commits and authorship

**Granular history.** Target 200–250 commits for the finished repo (about 15–20 per day), each a real, working step: a module, its tests, a config, a data stage, a training script, an eval, a fix, a docs section. Conventional Commits with a scope, e.g. `feat(detect): add ONNX guard model`, `test(policy): cover canary in URL`, `data(fetch): add deepset source`. No empty, whitespace-only or padding commits; every commit passes `make check`. Note `git rev-list --count HEAD` in the daily log.

**Authorship.** All commits are mine (git user is already set). No `Co-Authored-By:` Claude trailers, no "Generated with Claude Code" lines, no `Claude-Session:` trailers, no AI footer in PRs. Don't change `git config user.name/email`. `.claude/settings.json` turns attribution off and the `commit-msg` hook strips anything that slips through; never bypass it.

**PRs.** One per day (`feat/day<N>-<topic>`), merged with `gh pr merge --merge --delete-branch` so every commit stays in history. PR body: what changed, how it was verified, numbers.

---

## 10. How to talk to me

- I'm a student: explain new concepts in one or two plain lines when they first appear.
- Run commands yourself. Only for things on my side (Windows, browser, sign-ups, keys) give me exact steps.
- When something fails, find the root cause first and tell me what it was in one line.
- End each working block with: what changed, how you verified it, what's next.
