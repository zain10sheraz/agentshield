# Using AgentShield

Three ways in, from smallest to biggest. All of them use the same checks (`ShieldCore`) and the
same policy file, `configs/policy.yaml`.

## 1. Python SDK

```python
from agentshield.sdk import Shield

shield = Shield.remote("http://localhost:8080")  # a running gateway; or Shield.local()
# a gateway that requires API keys: Shield.remote(url, api_key=...) or set AGENTSHIELD_API_KEY


@shield.guard_tool
def fetch_page(url: str) -> str: ...  # a tool you wrote; sync or async


page = fetch_page("https://example.invalid")  # a poisoned page comes back as a short notice
```

A tool call that the policy blocks raises `ToolCallBlocked` before the tool runs. A call that needs
a human raises `ApprovalRequired` (or pass `approve=callback`). If the gateway cannot be reached
you get `ShieldError` and the tool does not run.

## 2. MCP proxy (any MCP agent)

Put the proxy in front of an MCP server by changing its command in the agent's MCP config (the
agent talks to the proxy over stdio; the server can be a local command or a remote URL):

```
before:  python my_server.py
after:   python -m agentshield.mcp_proxy --gateway http://localhost:8080 -- python my_server.py
```

A remote server (Streamable HTTP) instead of a local command:

```
after:   python -m agentshield.mcp_proxy --upstream-url https://mcp.example.com/mcp
```

The proxy scans text results, embedded text resources (and text-like binary ones, decoded) and
resource-link descriptions; images and audio pass through unchanged. Headers for the remote
server (its own auth) are not configurable yet.

If the gateway requires API keys, put the key in the environment (`AGENTSHIELD_API_KEY=...`), not on
the command line; the proxy does not pass it on to the server it wraps.

Without `--gateway` the checks run inside the proxy (set `AGENTSHIELD_MODEL_DIR` for the model;
without it only the rules run). `--descriptions rules|full|off` controls the check of tool
descriptions.

## 3. Docker

```
make up-app        # gateway container on :8080 (needs data/onnx/deberta_v3_small)
make docker-demo   # a gullible agent + fake MCP server: unprotected vs protected
make down
```

The demo prints, per scenario, whether the planted fake secret leaked without and with the proxy.
The decision log is `data/gateway-logs/decisions.jsonl` (hashes and short previews, never raw
text or secrets).

## 4. The web UI and the live dashboard

Start the gateway (`make serve-model`, or the Docker `gateway` container) and open
<http://localhost:8080>. The gateway serves, next to its API:

| URL | what | sign-in |
| --- | --- | --- |
| `/` | overview: what it is, headline numbers, benchmark table, quick start | no |
| `/about` | architecture, guard model, how the benchmark measures, limits | no |
| `/login` | sign-in form | - |
| `/dashboard` | live view: totals, a stacked timeline, the latest decisions with reasons | **yes** |
| `/stats`, `/decisions` | the JSON behind the dashboard | **yes** (401 without a session) |
| `/health`, `/scan`, `/check_call`, `/inspect_output` | the checks API for agents | no |

**Sign-in.** One account: `DASHBOARD_USER` (default `admin`) and `DASHBOARD_PASSWORD` in `.env`. If
the password is unset the gateway makes a random one and prints it once in its log
(`docker compose logs gateway | grep sign-in`). Sessions are HMAC-signed, HTTP-only cookies lasting
12 hours (`DASHBOARD_SECRET` keeps them valid across restarts); five wrong passwords in a minute
lock that address out for the rest of the minute. The agent-facing API stays open on purpose: keep
the gateway on a trusted network or behind your own reverse proxy. The dashboard reads the decision
log, which never holds raw text or secrets. The pages load no external fonts, scripts or images.

![dashboard](img/ui-dashboard.png)

## 5. The model gate (for contributors)

`make gate` (CI runs it on every pull request that touches the detector, policy, configs or gate
data) scores the published guard model, at the revision pinned in `configs/gate.yaml`, through the
gateway's own detector on a committed sample of the frozen test and OOD sets
(`tests/gate/gate_set.jsonl`) and compares it with `results/gate_baseline.json`. A drop in F1 or a
rise in the false-positive rate beyond the tolerances fails the check. After an intended change,
refresh the baseline with `uv run python training/gate.py --update-baseline` and review the diff.
