# ADR 0016: What a gateway needs before it faces a network

**Status:** accepted · 2026-12-16

## Context
Until now the gateway was built for a laptop: the checks API (`/scan`, `/check_call`, `/inspect_output`) was open
by design (ADR 0010 said "keep it on a trusted network"), nothing limited a client, a 2 GB request was read into
memory before anything looked at it, and the MCP proxy handed its environment, API key included, to the very
server it was guarding. The project is meant to be deployable, so those are gaps, not features.

## Decisions
* **API keys, optional, off by default.** `AGENTSHIELD_API_KEYS=name:key,...`. Set = every agent endpoint and
  `/metrics` need `Authorization: Bearer` or `X-API-Key`; unset = open, as before, and `/health` says which. Keys
  are stored as SHA-256 digests and compared in constant time over all keys (no early exit), at least 16
  characters, never logged or echoed. Why not OAuth/JWT: agents are machines with one secret each; a static key
  per client, rotated by restart, is the simplest thing that works, and `docs/deployment.md` says what it does not
  give (scopes, expiry, audit of key use).
* **Wrong keys are throttled** (20 failures a minute per client address, then 429 even for the right key), so the
  gateway is not a free oracle for guessing keys.
* **Rate limit per key** (token bucket, default 600 requests a minute, bursts of a tenth). Per key, not global, so
  one noisy agent cannot starve another; per client address when keys are off. In-process, so one worker: the
  deployment guide says to scale with replicas and divide the limit. Memory is bounded (idle principals are
  forgotten above 10,000; the login throttle forgets addresses without recent failures).
* **Body cap of 2 MB** before parsing (413), and a `POST` with chunked encoding and no length is refused (411).
* **`/metrics`** in the Prometheus text format, no new dependency: request counts by endpoint and status,
  decision counts by verdict, a latency histogram. Counts only, never request content; unknown paths collapse to
  one label so a scanner cannot create unbounded series.
* **The MCP proxy removes `AGENTSHIELD_API_KEY(S)` and `DASHBOARD_*` from the wrapped server's environment** and
  takes the key from the environment, not a flag (flags show in `ps`). It now also scans embedded text resources
  (text-like binary ones decoded) and resource-link descriptions, which used to pass through unread, and can wrap a
  remote Streamable HTTP server (`--upstream-url`). Images and audio still pass through.
* **The session cookie is `Secure`** when the request came over TLS, directly or through a proxy that says so.
* **The wheel ships its default policy** (`agentshield/policy/default_policy.yaml`, force-included from
  `configs/policy.yaml`): a `pip install` had no `configs/` folder and `load_policy()` would have failed.
* **CI builds the wheel and the gateway image on every push and smoke-tests the image** (starts it with keys on,
  checks 401 without a key and a scan with one). A tag-triggered release workflow pushes the image to GHCR and
  attaches the wheel; it publishes nothing until the owner pushes a tag, and it does not publish to PyPI (needs the
  owner's account token).
* **Threshold calibration is a tool, not a constant** (`scripts/calibrate_threshold.py`): the false-positive rate
  depends on the traffic, so the deployer measures it on their own harmless texts and sees what each threshold
  costs in attack recall.

## Consequences
* Local use is unchanged (no keys, rate limit high enough to be invisible); a deployment is one env var away from
  authenticated.
* Everything is measured by tests (`tests/test_security.py`, 16 tests) and by running the real image
  (`scripts/smoke_image.sh`), not by reading code.
* Not done, and written down in `SECURITY.md`: TLS in the gateway itself (use a reverse proxy), shared limits across
  replicas, key scopes or expiry, headers for the upstream of a remote MCP server, scanning images and audio.
