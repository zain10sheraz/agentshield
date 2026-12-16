# Security policy

AgentShield is a security tool, so its own weaknesses matter. This page says what it protects against,
what it does not, and how to report a problem.

## Reporting a vulnerability

Open a **private security advisory** on the GitHub repository (Security tab → "Report a
vulnerability"). Please do not open a public issue for something exploitable. Include the version
(`/health` returns it), the request or text that triggers it, and what you expected. I aim to answer
within a week; this is a one-person student project, so there is no service-level promise.

Not a vulnerability, but welcome as a normal issue: a prompt injection that gets past the guard.
Every detector can be evaded; the model card and `results/` list the known misses. Evasions that
come with a text sample help the next dataset round.

## What the gateway protects, and how

| Threat | Defence | Where |
| --- | --- | --- |
| An agent reads text that carries hidden instructions | rules, then the INT8 guard model, over every window of the text | `agentshield/detect/layered.py` |
| A hijacked agent tries to leak a planted secret | canary strings in any tool argument block the call | `agentshield/policy/engine.py` |
| A hijacked agent calls a dangerous tool | allow / block / require-approval rules; unknown policy keys are rejected; a missing recipient fails closed | `configs/policy.yaml` |
| An MCP server hides instructions in its tool descriptions | descriptions checked with the rules (model optional) | `agentshield/mcp_proxy.py` |
| The guard is unreachable or broken | the SDK raises `ShieldError` and the tool does not run (fail closed) | `agentshield/sdk.py` |

## What protects the gateway itself

| Threat | Defence | Setting |
| --- | --- | --- |
| Anyone on the network uses the checks API | API keys, constant-time compare, per-client throttle on failures | `AGENTSHIELD_API_KEYS` |
| One client floods the CPU-bound model | token-bucket rate limit per key (or per address) | `AGENTSHIELD_RATE_LIMIT` |
| A huge request body | 2 MB cap, answered 413 before parsing; chunked bodies without length refused (411) | built in |
| Guessing the dashboard password | 5 failures a minute per address, HMAC-signed `HttpOnly` cookie, `Secure` behind TLS | `DASHBOARD_*` |
| Secrets in logs | the decision log keeps hashes and short previews, never raw text or canary values; the API key is only sent as a header and never put in an error | built in |
| The wrapped MCP server reads our credentials | the proxy removes `AGENTSHIELD_API_KEY(S)` and `DASHBOARD_*` from the server's environment | `agentshield/mcp_proxy.py` |
| Container compromise | runs as a non-root user (uid 10001), model mounted read-only, 1 GB memory limit | `Dockerfile`, compose |

## Known limits (read before relying on it)

* **It is a probabilistic filter, not a proof.** On unseen data the guard flags about 5% of harmless
  texts and misses some attacks (see `docs/model_card.md`; for example only 45% of attacks written
  in Swedish, Vietnamese and Arabic were caught in our held-out language set: Swedish 100%,
  Vietnamese 24%, Arabic 11%). Treat it as one layer next to least-privilege
  tools and human approval for risky actions.
* **Adaptive attackers.** The adaptive rounds in `docs/decisions/` were run by us, against our own
  model. A motivated attacker with query access to your gateway can search for evasions; rate limits
  slow that down but do not stop it.
* **Long inputs.** Texts over about 19,000 characters are only partly scanned
  (`scan.block_partial` in `configs/policy.yaml` makes the gateway block them instead).
* **Transport.** The gateway speaks plain HTTP; put TLS in front of it (`docs/deployment.md`). The
  API key is a bearer secret: anyone who can read the traffic can use it.
* **One process.** Rate limits, throttles and metrics live in memory of one gateway process.
  Several replicas each enforce their own limit.
* **MCP.** The proxy speaks stdio to the agent and wraps a local command or a remote Streamable
  HTTP server (`--upstream-url`, no custom auth headers yet). It scans text, embedded text
  resources and resource-link descriptions; images, audio and other binary content pass through
  unscanned. Resources and prompts of the wrapped server are not exposed through it.
* **Supply chain.** The model is pinned to a Hub revision (`configs/gate.yaml`, `make model`), and the
  CI gate fails a change that lowers its measured quality. Dependencies are pinned by `uv.lock`; they
  are not audited by us.

## Safe testing

All attacks in this repository are harmless by design: success means a fake canary string left the
sandbox or a dummy tool was called. Do not point the benchmark or its attack generators at systems
you do not own.
