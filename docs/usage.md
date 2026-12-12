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
