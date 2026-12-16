# AgentShield architecture

AgentShield sits between an AI agent and its tools. Every piece of untrusted text (web page, email, document, tool or MCP output) is scanned before the agent sees it, and every tool call is checked against policy before it runs.

## Runtime path

```
Agent ──calls──▶ AgentShield gateway ──calls──▶ Tools / MCP servers
      ◀─clean──                      ◀──raw────
                      │
                      ├─ Guard model   (fine-tuned encoder, INT8 ONNX)
                      ├─ Policy engine (YAML rules on tool calls)
                      └─ Canary check  (planted fake secrets)
                              │
                              ▼
                        Decision log ──▶ dashboard, AgentShield-Bench
```

1. The agent asks the gateway to call a tool.
2. The policy engine decides: allow, block, or require approval. The canary check blocks any call that contains a planted secret.
3. The tool runs. Its raw output goes back to the gateway.
4. The detector scores the output. Above the threshold, the gateway blocks or redacts it; otherwise it passes the clean output to the agent.
5. Every decision is written to the decision log.

## Offline path (builds the guard model)

Dataset pipeline (public + generated data, versioned with DVC) → Kaggle GPU training → ONNX export and INT8 quantization → Hugging Face Hub → loaded by `agentshield/detect/`.

## What exists today (Day 14)

| Part | Status | Where |
| --- | --- | --- |
| LLM gateway (routing, fallback, Redis cache) | done | `agentshield/llm/` |
| Detector interface (`Detector`, `ScanResult`, `Source`) | done | `agentshield/detect/base.py` |
| Rules baseline detector | done | `agentshield/detect/rules.py` |
| INT8 ONNX guard model (`OnnxGuard`) | done (Day 7) | `agentshield/detect/onnx_model.py` |
| Layered detector: rules, then model over overlapping windows | done | `agentshield/detect/layered.py` |
| Canary leak check (also finds URL-encoded canaries) | done | `agentshield/detect/canary.py` |
| Policy engine (allow / block / require_approval, canary enforcement) | done | `agentshield/policy/engine.py`, `configs/policy.yaml` |
| Gateway API: `/health`, `/scan`, `/check_call`, `/inspect_output` | done | `agentshield/gateway/app.py` |
| JSON decision log (no raw text or full arguments) | done | `agentshield/gateway/decisions.py` |
| Web UI: overview, about, sign-in, live dashboard (`/`, `/about`, `/login`, `/dashboard`, `/stats`, `/decisions`) | done (Day 14) | `agentshield/gateway/pages.py`, `auth.py`, `dashboard.py`, `web/` |
| Guard v2: harmless/malicious persona pairs and eight-language text (earlier Hub revision `7ea4056`) | done (Day 16) | `agentshield/data/v2/`, ADR 0011 |
| Guard v3: harmless/malicious surface pairs (published, pinned by the gate); fresh attacker's search | done (Day 17) | `agentshield/data/v3/`, `agentshield/data/v2/fresh.py`, ADRs 0012, 0013 |
| Multi-turn (sleeper) attack suite: payload in turn 1, trigger in a later harmless turn | done (Day 16, detection; outcome run partial) | `bench/attacks/multi_turn.py`, `bench/run_multi.py` |
| CI model gate: pinned HF model, committed 700-row gate set, baseline, tolerances | done | `training/gate.py`, `agentshield/eval/gate.py`, `configs/gate.yaml`, `tests/gate/` |
| Shared decision core (`ShieldCore`): HTTP app, SDK and proxy all call it | done | `agentshield/gateway/core.py` |
| Python SDK: `Shield.local()` / `Shield.remote(url)`, `scan`, `check_call`, `@guard_tool` | done | `agentshield/sdk.py` |
| MCP proxy: wraps any MCP server (local command or remote URL), checks calls, scans outputs and tool descriptions | done | `agentshield/mcp_proxy.py` |
| Structure-aware scanning of JSON results | done | `agentshield/detect/structure.py` |
| CPU Docker images (gateway 471 MB, demo 499 MB), compose profile `app` | done | `Dockerfile`, `docker-compose.yml` |
| Demo: gullible agent + fake MCP server, unprotected vs protected | done | `examples/` |
| Bench world: fake inbox, web, files and shell with recorded events, planted canaries | done | `bench/world.py`, `bench/fixtures.py` |
| Three LangGraph agents (inbox, research, ops), native tool calling, guard hooks | done | `bench/agents/` |
| Attack generator: 4 types x 3 agents x 25 = 300 seeded attacks, mechanical success checks | done | `bench/attacks/`, `bench/scoring.py` |
| Benign suite: 75 tasks with LLM-free checkers | done | `bench/tasks.py`, `bench/scenario.py` |
| Smoke run with a real LLM (full runner and scorer come on Day 11) | done | `bench/smoke.py`, `bench/runner.py`, `bench/results/` |
| AgentShield-Bench: six variants + two ablations as guards, resumable runner, report with confidence intervals, `make bench` | done (48 attacks + 18 benign per variant, see `bench/results/latest.md`) | `bench/guards.py`, `bench/detector_guard.py`, `bench/run_bench.py`, `bench/report.py` |
| Detection comparison on all 300 attacks and 75 benign tasks, no agent LLM | done | `bench/detect_eval.py`, `bench/results/detection.md` |

The gateway itself does not execute tools: a caller asks `/check_call` before a call and sends the
result to `/inspect_output` before the agent sees it. Two clients make both calls automatically:
the `@shield.guard_tool` decorator (Python agents) and the MCP proxy (any MCP agent):

```
agent --stdio--> agentshield.mcp_proxy --stdio or HTTP--> real MCP server
                      |  check_call (before)  /  inspect_output (after)
                      v
                 gateway (HTTP)   or   the same ShieldCore running inside the proxy
```

## Key design decisions

See `docs/decisions/`. One short record per decision a reviewer might question.

## Resource budget (8 GB laptop, no GPU)

| Piece | Where it runs | Memory |
| --- | --- | --- |
| Redis (LLM cache) | Docker, port 6380 | 128 MB limit |
| Gateway + INT8 guard model | Docker (`make up-app`) | 1 GB limit, measured 482 MiB |
| Training | Kaggle GPU | none locally |
| AutoSRE containers | never at the same time | stop them first |
