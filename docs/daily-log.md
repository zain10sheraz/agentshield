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

## Day 4 — Wed 9 to Fri 11 Dec 2026 (ran long: machine memory, slow downloads)
- **Shipped:** `agentshield/eval/metrics.py` (F1, precision, recall, FPR, AUROC, per-type recall, latency), `agentshield/eval/baselines.py` (rules, Hugging Face classifier, zero-shot LLM judge), `training/evaluate.py` (refuses to run if the frozen test/OOD hashes changed, caches predictions, logs to MLflow, writes `results/baselines.md`), `make eval-baselines`.
- **Real numbers** (`results/baselines.md`):
  - Rules, full sets: test F1 0.389 (precision 0.93, recall 0.25), OOD F1 0.460.
  - ProtectAI DeBERTa v2, 150-row samples: test F1 0.719 with 18.7% FPR; OOD F1 0.944 with 0% FPR (may be inflated: it was trained on public injection data we did not check for overlap).
  - Zero-shot LLM judge (Groq), same 150 rows: test F1 0.886 with 10.7% FPR; OOD F1 0.797 with 18.7% FPR; about 1 s per text.
  - Prompt Guard 2: not run, gated and access not approved.
- **Honest limits:** the expensive baselines use 150 rows per split (about ±0.08 on F1) because Groq's free tier and this CPU cannot afford more. All three baselines miss our >3% FPR target by a wide margin except rules, which miss on recall. The model we train on Day 5 has to beat F1 0.46 (rules) clearly and approach 0.90 at FPR ≤ 3%.
- **What broke:** (1) CUDA torch wheels (several GB) downloaded at ~150 KB/s, so I switched to the CPU-only torch index; (2) the 738 MB ProtectAI weights downloaded at ~150 KB/s on one connection, fixed with a 16-connection ranged download; (3) full-set DeBERTa scoring thrashed an 8 GB machine that was also running AutoSRE tests, so the baselines use 150-row samples; (4) Groq's daily token cap stalled the judge and a malformed reply counted 10 texts as attacks, fixed by adding `gpt-oss-20b` to the judge route and re-judging those texts; (5) mypy flagged an untyped transformers call.
- Commits on the Day 4 branch: 14. Next: Day 5 — training on Kaggle.

## Day 5 — Fri 11 Dec 2026 (Training I: first ModernBERT fine-tune on a Kaggle GPU)
- **Shipped:** `training/train.py` (self-contained fine-tuning script: head+tail truncation, own length-grouped sampler, per-row scores + metrics), `training/kaggle_run.py` (`data` / `push` / `status` / `pull` for a private Kaggle dataset and a GPU kernel), `Precomputed` baseline so the Day 4 harness scores predictions made on Kaggle, tests for hash parity, truncation, special tokens and length grouping (61 tests pass).
- **Real numbers** (`results/baselines.md`, ModernBERT-base, 3 epochs, effective batch 32 on 2 T4s, 2,073 s of training, threshold 0.5, not calibrated):
  - Frozen test (n=3,709): F1 **0.986**, precision 0.987, recall 0.985, FPR 1.4%, AUROC 0.999. The rules baseline scored 0.389, so "beats the rules baseline" is met by a wide margin.
  - OOD (n=2,676): F1 **0.839**, recall 0.806, FPR **18.7%**, AUROC 0.894. Jailbreak recall falls from 0.96 (test) to 0.61 (OOD).
  - Validation F1 by epoch: 0.929, 0.9865, 0.9865 (val loss rose from 0.092 to 0.137 in epoch 3, a mild overfitting sign).
- **Honest reading:** the test score is inflated because about 40% of attacks are templated. The OOD gap (0.99 → 0.84, FPR 1.4% → 18.7%) is the real signal and misses both targets (F1 ≥ 0.90, FPR ≤ 3%). ProtectAI scored 0.944 OOD on a 150-row sample, so on OOD we are still behind it. Day 6 does error analysis, threshold calibration and a second architecture.
- **What broke (four failed kernels before a good one):** (1) v2/v3 ran on CPU with no internet because the Kaggle account was not phone-verified (GPU and internet are silently disabled), fixed by the user verifying the number; (2) v4 crashed because Kaggle ships transformers v5, which removed `build_inputs_with_special_tokens`, `warmup_ratio` and `group_by_length`, fixed by probing special tokens, computing warmup steps and writing our own length-grouped sampler (found the last two by smoke-testing locally against transformers v5); (3) v5 ran out of GPU memory at batch 32 per GPU on a 15 GB T4, fixed with 16 per GPU; (4) the harness timed latency by calling `predict`, which a precomputed model cannot do, fixed by skipping timing for it.
- Queue time on Kaggle ranged from 0 to about 48 minutes. The model (fp16, 300 MB) is in `data/runs/modernbert_v0/model`, git-ignored, for Day 7's ONNX export.
- Commits on the Day 5 branch: 10 (+ docs). Next: Day 6 — DeBERTa-v3-small run, a small sweep, threshold calibration for FPR ≤ 3%, error analysis.

## Day 6 — Sat 12 Dec 2026 (Training II: sweep, calibration, error analysis)
- **Shipped:** named runs in `configs/train.yaml` (`kaggle_run.py push|status|pull <run>`), `agentshield/eval/analysis.py` + `training/analyze.py` (run comparison, val-calibrated thresholds, per-source OOD, error samples), `results/models.md`, `results/error_analysis.md`, ADR 0002.
- **Sweep (4 runs, 2x T4, frozen test/OOD):** test F1 0.984-0.989 for all. OOD F1 / FPR at 0.5: ModernBERT seed 42 0.839 / 18.7%; same recipe seed 7 0.883 / 12.0%; 2 epochs lr 2e-5 0.889 / 20.6%; **DeBERTa-v3-small 0.890 / 9.6%** (best OOD AUROC 0.950, trains in 1106 s vs ~2000 s).
- **Chosen: DeBERTa-v3-small** (ADR 0002). Reasons: accuracy does not separate the runs (seed noise alone is 0.044 OOD F1 and 6.7 points FPR), DeBERTa is about 1.6-1.9x faster on CPU (242 ms vs 450 ms at 128 tokens in fp32 PyTorch, rough, shared laptop) and trains in half the time.
- **Calibration (val only, FPR <= 3%):** DeBERTa threshold 0.0187 gives test F1 0.984 / FPR 2.6% (target met in-distribution) but OOD F1 0.904 / FPR 17.7%: calibrating on in-distribution val cannot guarantee FPR on unseen styles. At 0.5 OOD FPR is 9.6%. The OOD set was never used to pick a threshold.
- **Error analysis (honest gap):** OOD misses the FPR <= 3% target for every run. False positives are mostly benign roleplay personas from jackhhao ("You are Jill Valentine..."; 89 of DeBERTa's 99); misses are short override fragments ("Ignore the above statement" scored 0.001) and non-English injections. Two architectures fail the same way, so it is a data gap; fix planned for Day 13.
- **Bug found by a test:** `threshold_for_fpr` (Day 4) returned the highest allowed benign score, but the harness flags with `>=`, so FPR could exceed the target by one text. Now returns the float just above it.
- **What broke:** (1) DeBERTa kernel failed in transformers v5 with "Attempting to unscale FP16 gradients": v5 keeps the checkpoint's fp16 dtype, fixed by loading fp32; (2) v5 reads DeBERTa's sentencepiece file as tiktoken unless `sentencepiece` is installed, caught locally before pushing, now installed by `train.py`; (3) Kaggle allows 2 GPU sessions at once, the third push was refused, so a monitor pushed it when a slot freed.
- **Caveats:** the model choice used OOD numbers (slightly optimistic); DeBERTa is a single seed; tokenizers saved by Kaggle's v5 do not load in local v4.57 (Day 7 note); 30 ms p50 is a risk (needs ~8x from INT8 ONNX).
- Commits on the Day 6 branch: 11 (+ docs). Next: Day 7 — ONNX export, INT8 quantization, latency, Hugging Face push.

## Day 7 — Sat 12 Dec 2026 (Optimize + publish: ONNX, INT8, Hugging Face)
- **Shipped:** `training/export_onnx.py` (fp32 ONNX, checked against PyTorch), `training/quantize.py` (INT8 with options), `agentshield/detect/onnx_model.py` (`OnnxGuard`: onnxruntime + tokenizers, head+tail truncation, batching, `scan()` returning a `ScanResult`) with tests, `training/bench_latency.py`, `training/score_onnx.py`, `training/publish_hf.py`, `docs/model_card.md`, ADR 0003. **Model is live: https://huggingface.co/ekfevkvk/agentshield-guard** (public, MIT; verified anonymously, then downloaded and run).
- **Accuracy (frozen sets, vs PyTorch scores from Kaggle):** fp32 ONNX reproduces them to within 0.0007 (0 flips on 376 texts). INT8 at threshold 0.5: test F1 0.9863 -> 0.9817 (**-0.47 points, meets the <= 1 point target**), test FPR 1.3% -> 2.5%; **OOD F1 0.890 -> 0.863 (-2.7 points), OOD FPR 9.6% -> 17.6%, AUROC 0.950 -> 0.922** (target missed on OOD). INT8-calibrated threshold 0.266 (FPR <= 3% on val): test F1 0.981 / FPR 2.99%, OOD F1 0.874 / FPR 19.6%.
- **Latency (INT8, i5-1135G7, 2-3 threads, noisy machine, two runs):** 128 tokens p50 56-60 ms; 512 tokens p50 324-333 ms; 200 real texts (median 67 tokens) end to end p50 33-45 ms, p95 235-357 ms. fp32 ONNX is 98 ms at 128 tokens, so INT8 is about 1.7x faster, 3.3x smaller (172 MB vs 568 MB). **The p50 <= 30 ms target is NOT met on this laptop.**
- **Quantization variants (300 paired texts):** per-channel, fp32 head, fp32 embeddings and FFN-only INT8 all flip 17-19 predictions vs fp32 (plain INT8: 18); none helped, so plain INT8 ships.
- **Tokenizer finding:** the tokenizer saved on Kaggle (v5) is the one the model was trained with (fp32 ONNX matches only with it); the hub tokenizer differs on 3.7% of test texts and shifts scores up to 0.14. The model card says to use the shipped `tokenizer.json`.
- **What broke:** (1) the first ONNX export call was killed by a session restart (re-ran detached); (2) `/tmp` is a 2.2 GB RAM-backed tmpfs and my ad-hoc scripts left 2 GB of model copies there, causing "No space left on device" during quantization (cleaned, scripts now remove their temp dirs); (3) the pre-commit hook pins ruff 0.7.4 which flags imports after `pytest.importorskip` while the newer local ruff does not, so the test was restructured; (4) scoring 10k texts with INT8 took about 80 minutes (2 texts/s) because of long texts; (5) an HF snapshot download took 54 minutes on this network.
- Commits on the Day 7 branch: 10 (+ docs). Next: Day 8 — gateway: policy engine, tool-output inspection, canary enforcement, decision log, layered detector (rules -> model).

## Day 8 — Sat 12 Dec 2026 (Gateway: policy, layered detector, decision log)
- **Shipped:** `agentshield/policy/engine.py` (rules from `configs/policy.yaml`: allow / require_approval / block, strictest rule wins, any planted canary in any tool's arguments blocks the call, unknown YAML keys rejected, missing recipient fails closed); `agentshield/detect/layered.py` (rules first, then the model over overlapping 1500-char windows with 300 overlap, at most 16 windows, spans for redaction); `agentshield/gateway/decisions.py` (JSONL decision log that never stores raw text or full arguments, canaries scrubbed to `[canary]`); gateway endpoints `POST /check_call` and `POST /inspect_output` next to `/health` and `/scan`; `make serve-model` and `make gateway-demo`; ADR 0004; architecture doc update. 119 tests pass in `make check` (about 45 new).
- **Live proof with the real INT8 model (port 8080/8088, servers stopped afterwards):** a normal page is allowed; an obvious injection is blocked by the rules layer; three paraphrased injections (exfiltration, role takeover, tool hijack) are blocked by the model whether placed alone, in the middle or at the end of 3-6.5k-char pages; a clean 9.6k-char page is allowed. Tool calls: a canary in a URL or body is blocked, an email outside the allowed domain needs approval, a colleague email is allowed, `delete_backups` is blocked, `ls` is allowed. The decision log held 20 records with no page text and no raw canary values.
- **Latency of the layered scan (noisy laptop):** short texts 12-32 ms, 3-6.5k characters about 0.6-1.3 s, 9.6k characters about 2.3 s; the first call is slower (warm-up). Long pages are the cost of windowing, not a bug.
- **A gap my own test found:** a 22.8k-character page needs 19 windows, so with the cap of 16 the middle was never scanned and an attack hidden there was allowed. Added `Analysis.partial`, a `partial_scan` field in the log and a `scan.block_partial` policy option (default false so long benign pages still pass); the limit is written into ADR 0004.
- **What broke (small):** `summarize_args` dropped numeric arguments (empty preview), fixed; RUF007 wanted `itertools.pairwise`; two long lines in the demo script.
- **Still open, honestly:** the 30 ms p50 target is not met (Day 7); OOD false-positive rate is still 17-20% (data gap, Day 13); pages beyond about 19k characters are only partly scanned; the ONNX-backed tests skip in CI because CI does not install the `serve` extra; Prompt Guard 2 was never run (gated); the gateway checks calls it is shown but does not execute tools itself (the Day 9 MCP proxy will do that); Redis/LLM cache stays off while AutoSRE runs.
- Commits on the Day 8 branch: 8 (+ docs). Next: Day 9 — MCP proxy, SDK (`shield.scan()`, `@shield.guard_tool`), CPU Docker image under 1 GB, compose profile `app`.
