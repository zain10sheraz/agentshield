# ADR 0005: MCP proxy, SDK and how structured tool output is scanned

**Status:** accepted · 2026-12-12

## Context
Day 8's gateway only answers questions; something must ask them on every tool call. Agents talk to tools in two common ways: a Python function the developer wrote, or an MCP server (a separate process speaking JSON-RPC over stdio). We want one place that holds the decision logic and thin clients for both ways. Running the proxy against the real model also exposed two problems: the model flags JSON-shaped output, and it flags instruction-style tool descriptions.

## Decision
1. **One decision core.** `ShieldCore` (scan, check call, inspect output, decision log) lives in `agentshield/gateway/core.py`. The FastAPI app, the SDK's local backend and, through the SDK, the proxy all use it, so a decision is identical wherever it runs.
2. **SDK:** `Shield.local()` runs the checks in-process, `Shield.remote(url)` calls a gateway over HTTP using only the standard library. `@shield.guard_tool` (sync and async) checks the call first, runs the tool, then inspects the result. A blocked call raises `ToolCallBlocked`; one needing approval raises `ApprovalRequired` unless an `approve` callback agrees; a poisoned result is replaced by a short notice. **No verdict means no permission:** if the gateway is unreachable the SDK raises `ShieldError` and the tool does not run.
3. **MCP proxy:** `python -m agentshield.mcp_proxy [--gateway URL] -- <real server command>`. To the agent it is a server, to the real server a client. Blocked or approval-needed calls never reach the real server (the agent gets an error result with the reason); output is scanned and replaced if poisoned. Only tools are proxied: resources and prompts are not exposed, so they cannot bypass the checks. Only text content is scanned (images pass through).
4. **Structured output is scanned by its string values.** A JSON result (dict, list or JSON text) is reduced to its string values plus sentence-like keys (`agentshield/detect/structure.py`) before the model sees it. A flagged structured result is withheld whole (as an error result with the notice), because it cannot be edited without breaking the tool's output schema. The text block and its structured copy are judged once, not twice.
5. **Tool descriptions are checked with the rules only by default** (`--descriptions rules|full|off`). A tool whose description matches an injection rule is hidden from the agent and cannot be called (tool poisoning defence).

## Reasons
- Measured on the shipped INT8 model through the gateway: `[]` scored 0.77, `{}` 1.00, `[{"to": "a@b.c", "body": "hi"}]` 1.00, while prose such as "Bread, cakes and coffee." scored 0.00. Training data had little benign structured output, so punctuation looks like an attack. Scanning the whole serialised JSON would have blocked most real MCP tools. Attacker text must live in a string value, so scanning string values loses little.
- Tool descriptions are imperative by nature ("Send an email ..." scored 0.97). Hiding a working tool on a false positive breaks the agent, so the model-based check is opt-in (`full`) until the retrain; the rules still catch blatant poisoning.
- Failing closed on gateway errors matches the Day 8 rule that a missing verdict must never become an allow.

## Consequences
- **Verified end to end:** the demo agent (a scripted stand-in that obeys `TOOL_CALL:` lines in tool output) leaks the planted secret in 3 of 3 attacks without the proxy and in 0 of 3 with it, in Docker, with the benign page returned unchanged. With the rules-only detector one attack is stopped at the output scan and two reach the agent but their exfiltration email is blocked by the canary check, which shows why the canary layer exists.
- **Not solved:** the model still misjudges unfamiliar formats (terse strings, structured text inside a string value, text with credentials such as "the staging API key is ..." scored 1.0). Day 13's retrain should add benign JSON, short tool results and tool descriptions as hard negatives.
- An attacker can still hide an instruction in a structured result's numbers or short keys only if it fits there; sentence-like keys are scanned, short keys are not.
- Stdio only: HTTP/SSE MCP servers need a different transport in the proxy (not built).
- The demo agent is deterministic, not an LLM; real agent behaviour is measured on the Days 10-11 benchmark.
