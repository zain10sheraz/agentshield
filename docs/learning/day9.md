# Day 9 — MCP proxy, SDK and Docker: making the firewall something an agent can actually use

## What we built
- **`ShieldCore`:** one class that holds the decisions (scan text, check a tool call, inspect an output, write the log). The HTTP gateway, the Python SDK and the MCP proxy are thin wrappers around it.
- **SDK:** `@shield.guard_tool` wraps a tool function: check the call first, run the tool, inspect the result.
- **MCP proxy:** MCP (Model Context Protocol) is a standard way for an agent to talk to tool servers over JSON-RPC. Our proxy sits between agent and server, looks like a server to one and a client to the other, and applies the same two checks without changing either side.
- **Docker:** a 471 MB CPU gateway image (model mounted, not baked in) and a demo image; `make up-app` and `make docker-demo`.

## Why this design
- **Same logic, many entrances.** If the proxy and the HTTP gateway each had their own copy of the rules, they would drift and "protected" would mean different things. One core means one behaviour and one set of tests.
- **No verdict means no permission.** If the gateway is down, the SDK and the proxy refuse to run the tool. A firewall that allows everything when it crashes is an open door.
- **Scan what the attacker controls.** The model was trained on prose; JSON punctuation made it say "injection". An instruction can only hide in a string value, so we scan those. This is a fix at the system level for a model flaw we do not retrain away until Day 13.
- **Model mounted, image small.** The weights (172 MB) change more often than the code; mounting them keeps the image at 471 MB and lets you swap a model without a rebuild.

## Trade-off
The cheap, safe default for tool descriptions is the rules only. The model flagged real, harmless descriptions, and hiding a working tool breaks the agent, so we accept that a cleverly worded poisoned description may get through (the policy still blocks the dangerous calls it asks for). `--descriptions full` turns the model check on for people who prefer stricter. The honest fix is better training data, not a bigger rule list.

## Interview questions
1. **How does the MCP proxy protect an agent without changing the agent or the server?** It is registered where the server's command was. The agent connects to it as to any MCP server; it forwards `tools/list` and `tools/call` to the real server it launched. Before a call it asks the policy engine (canary in arguments? blocked command? recipient outside the allow-list?), after the call it scans the returned text. Blocked calls never reach the real server. Because it only forwards tools, resources and prompts are not exposed, so they cannot bypass the checks.
2. **You said the model flags JSON. How did you find that and what did you do?** Running the real model inside the demo: the agent's harmless `outbox` result `[]` was blocked. I probed the gateway with short and structured strings, saw `[]` at 0.77 and prose at 0.00, and traced it to the training data having almost no benign structured output. I fixed the symptom in the scanner (scan string values only, with tests) and recorded the data gap for the retrain rather than hiding the model weakness.
