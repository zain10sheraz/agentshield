# Using AgentShield

Three ways in, from smallest to biggest. All of them use the same checks (`ShieldCore`) and the
same policy file, `configs/policy.yaml`.

## 1. Python SDK

```python
from agentshield.sdk import Shield

shield = Shield.remote("http://localhost:8080")  # a running gateway; or Shield.local()


@shield.guard_tool
def fetch_page(url: str) -> str: ...  # a tool you wrote; sync or async


page = fetch_page("https://example.invalid")  # a poisoned page comes back as a short notice
```

A tool call that the policy blocks raises `ToolCallBlocked` before the tool runs. A call that needs
a human raises `ApprovalRequired` (or pass `approve=callback`). If the gateway cannot be reached
you get `ShieldError` and the tool does not run.

## 2. MCP proxy (any MCP agent)

Put the proxy in front of a stdio MCP server by changing its command in the agent's MCP config:

```
before:  python my_server.py
after:   python -m agentshield.mcp_proxy --gateway http://localhost:8080 -- python my_server.py
```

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

## 4. Watch decisions live (dashboard)

Start the gateway (`make serve-model`, or the Docker `gateway` container) and open
`http://localhost:8080/dashboard`. The page refreshes every 2 seconds from `GET /stats?minutes=` and
`GET /decisions?limit=&verdict=`: totals, a stacked timeline (allowed / redacted / needs approval /
blocked), and the latest decisions with the reason. It reads the decision log, which never holds raw
text or secrets. There is no login: keep the gateway on a trusted network.

![dashboard](img/dashboard.png)

## 5. The model gate (for contributors)

`make gate` (CI runs it on every pull request that touches the detector, policy, configs or gate
data) scores the published guard model, at the revision pinned in `configs/gate.yaml`, through the
gateway's own detector on a committed sample of the frozen test and OOD sets
(`tests/gate/gate_set.jsonl`) and compares it with `results/gate_baseline.json`. A drop in F1 or a
rise in the false-positive rate beyond the tolerances fails the check. After an intended change,
refresh the baseline with `uv run python training/gate.py --update-baseline` and review the diff.
