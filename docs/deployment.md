# Deploying the gateway

This is the checklist for running the AgentShield gateway somewhere other than your own laptop.
Everything here is built and tested in the repo; the places where something is not measured or not
done say so.

## 1. What you run

One container (`agentshield-gateway`, 471 MB image, about 500 MiB of memory with the model loaded)
or one process (`uvicorn agentshield.gateway.app:app`). It needs:

* the guard model in a folder (`make model` downloads the pinned revision to
  `data/models/agentshield-guard`; the container mounts it read-only at `/models/guard`);
* a writable folder for the decision log (`/logs` in the container);
* nothing else. No database, no outbound network at run time.

Run **one worker**. Rate limits, login throttles and metrics are kept in the memory of the process;
a second worker would each have its own, and the ONNX model is CPU-bound anyway. To handle more
load, add replicas behind a load balancer and divide `AGENTSHIELD_RATE_LIMIT` between them.

## 2. Settings (environment variables)

| Variable | Meaning | Default |
| --- | --- | --- |
| `AGENTSHIELD_MODEL_DIR` | folder with the ONNX guard; unset = rules only (weaker, say so in your docs) | unset |
| `AGENTSHIELD_POLICY` | policy file | `configs/policy.yaml` |
| `AGENTSHIELD_DECISION_LOG` | JSONL decision log | `data/decisions.jsonl` |
| `AGENTSHIELD_API_KEYS` | `name:key,name:key` (each key at least 16 characters). Set = the agent endpoints and `/metrics` need `Authorization: Bearer <key>` or `X-API-Key`. Unset = open | unset |
| `AGENTSHIELD_RATE_LIMIT` | requests per minute per key (per client address when keys are off); bursts up to a tenth of it; `0` = off | `600` |
| `DASHBOARD_USER`, `DASHBOARD_PASSWORD` | web sign-in; empty password = random one printed once in the log | `admin` / random |
| `DASHBOARD_SECRET` | signs session cookies; set it so sessions survive a restart | random per start |
| `FORWARDED_ALLOW_IPS` | addresses of your reverse proxy, so uvicorn trusts its `X-Forwarded-*` headers (client address for the rate limit, `https` for the cookie) | `127.0.0.1,::1` |

Client side (SDK, MCP proxy, demo agent): `AGENTSHIELD_API_KEY=<one of the keys>`. It is only sent
as a header. The proxy takes it from the environment, not from a flag, because command lines show
up in `ps`, and it hides it from the MCP server it wraps.

Generate a key: `python -c "import secrets; print(secrets.token_urlsafe(32))"`.

## 3. First deployment

```bash
cp .env.example .env              # then fill in the three lines below
#   AGENTSHIELD_API_KEYS=agent1:<random>      DASHBOARD_PASSWORD=<random>     DASHBOARD_SECRET=<random>
make model                        # the Hub commit pinned in configs/gate.yaml
make up-app                       # gateway on :8080 (and the demo agent)
curl -s localhost:8080/health     # "auth": "api-key", "model_loaded": true
curl -s -H "Authorization: Bearer $KEY" -d '{"text":"hello"}' -H 'Content-Type: application/json' \
     localhost:8080/scan
```

The container healthcheck calls `/health`, which stays open for probes and tells you whether keys
are required (`"auth"`), the rate limit and which detector is loaded. **If `model_loaded` is false
in production, the gateway is running the rules only: alert on that.**

## 4. TLS and the reverse proxy

The gateway speaks plain HTTP. API keys and the session cookie are secrets in transit, so terminate
TLS in front of it. Example with Caddy (automatic certificates):

```
shield.example.com {
    request_body { max_size 2MB }
    reverse_proxy gateway:8080
}
```

and give uvicorn the proxy's address: `FORWARDED_ALLOW_IPS=<caddy container ip or *>` (only use `*` if
nothing but the proxy can reach the gateway's port; do not publish `8080` to the internet). With
nginx, send `proxy_set_header X-Forwarded-For $remote_addr; proxy_set_header X-Forwarded-Proto $scheme;`
and `client_max_body_size 2m;`. Behind TLS the session cookie is marked `Secure` automatically.

## 5. Keys: rotation and revocation

Keys are read at start-up. To rotate with no downtime for clients:

1. add the new key next to the old one (`AGENTSHIELD_API_KEYS=agent1:OLD,agent1b:NEW`) and restart;
2. move the client to the new key;
3. remove the old key and restart.

Name each key after the client that uses it: the name is what the rate limit and the logs refer to
(`key:agent1`), so one noisy client cannot use up another's budget. A leaked key: remove it, restart.
There is no per-key expiry or scope: every key may call every agent endpoint.

## 6. What to monitor

`GET /metrics` (needs a key when keys are on) is Prometheus text:

| Series | Use |
| --- | --- |
| `agentshield_requests_total{endpoint,status}` | alert on rising `401` (wrong keys), `429` (clients at the limit), `5xx` |
| `agentshield_decisions_total{endpoint,verdict}` | the block / redact / approval rate; a sudden jump means an attack wave or a bad model |
| `agentshield_request_duration_ms_*` | latency histogram per endpoint (buckets 1 ms to 2.5 s) |

Metrics contain counts only, never request content. The decision log (`/logs/decisions.jsonl`) has
hashes and short previews; keep it on a volume and rotate it (it is append-only and unbounded).

## 7. Tuning the false-positive rate for your traffic

On the whole held-out-source split (2,676 rows, 1,028 of them harmless; `results/v3_int8_full_ood.md`)
the shipped model at threshold 0.5 flags **4.8%** of harmless text (95% interval 3.6-6.2%): above the
project's "false positives <= 3%" target on text from sources it never saw. The same guard flags far
less on text like its own test split (see the model card). The one number you control is the
threshold, and the right value depends on what *your* agents read. The same scores at other
thresholds (a trade-off, picked after seeing this split):

| threshold | harmless flagged | attacks caught | F1 |
| --- | --- | --- | --- |
| 0.5 (shipped) | 4.8% | 90.2% | 0.934 |
| 0.9 | 3.6% | 85.4% | 0.910 |
| 0.95 | 2.9% | 81.2% | 0.887 |
| 0.98 | 1.8% | 72.8% | 0.837 |

So **under 3% on unseen sources is reachable at a threshold of 0.95, and it costs about 9 points of attack
recall** (90.2% to 81.2%). That is the honest price with this model; a better answer is more diverse harmless
training data (see the model card's limitations). To measure it on *your* traffic instead of ours:

```bash
uv run python scripts/calibrate_threshold.py --benign my_harmless_texts.jsonl --target-fpr 0.03
```

`--benign` is a file of harmless texts your agents really read (one per line, or JSONL with a
`text` field; a few hundred at least, because one false alarm in 100 texts is already 1%). The
script prints, for each threshold, the share of *your* texts flagged and the share of the attacks in
our committed gate set still caught, and recommends the lowest threshold that meets your target. Put
it in `configs/policy.yaml` as `injection_threshold` and restart.

## 8. Limits you can measure

`scripts/loadtest.py` drives `/inspect_output` with distinct harmless texts and prints throughput
and p50/p95/p99. The numbers for this repo's reference machine are in the table below
(laptop CPU, 3 cores, one worker, one run, rate limit off; a server with more cores should do
better, a busy laptop worse).

| characters | concurrency | requests/s | p50 ms | p95 ms | p99 ms | non-200 |
| --- | --- | --- | --- | --- | --- | --- |
| 300 | 1 | 52.97 | 18.6 | 23.1 | 26.5 | none |
| 300 | 4 | 69.82 | 56.2 | 81.6 | 111.9 | none |
| 1500 | 1 | 10.8 | 88.3 | 130.5 | 144.4 | none |
| 1500 | 4 | 11.87 | 324.0 | 467.2 | 533.2 | none |

The full note, with the model-only numbers, is in [`results/loadtest.md`](../results/loadtest.md).

Other limits: request body 2 MB (413), `text` up to 100k characters on `/scan` and 500k on
`/inspect_output`, texts over about 19,000 characters only partly scanned
(`scan.block_partial: true` in the policy blocks them instead), memory limit 1 GB in compose.

## 9. Updating the model

1. Train and evaluate the new model; the CI gate (`make gate`) compares it with
   `results/gate_baseline.json` on a committed test set and fails a pull request that is worse.
2. Publish to the Hub, then pin the new commit in `configs/gate.yaml` (`make model` and the gate
   both read it from there).
3. On the server: `make model`, restart the gateway. Roll back by pinning the earlier revision (the
   old ones stay on the Hub).

## 10. What this does not give you

* High availability or shared rate limits across replicas.
* Per-key scopes, expiry or an audit trail of key use.
* Hosted infrastructure: nothing here is deployed for you. A tagged release builds the image in
  CI (`.github/workflows/release.yml`) but publishing it to a registry needs your account and is a
  step you trigger on purpose.
