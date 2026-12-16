# Gateway load test (16 Dec 2026)

`scripts/loadtest.py` against `uvicorn agentshield.gateway.app:app` with the v3 INT8 guard, API keys on,
rate limit off (`AGENTSHIELD_RATE_LIMIT=0`, so the model is what is measured), one worker, ONNX
runtime using all 3 cores of the laptop (i5-1135G7 in WSL2, 4 GB RAM), nothing else running but an
idle process. HTTP on localhost, `POST /inspect_output`, 60 distinct harmless texts per row after 10
warm-up requests, one run. 300 characters is about 50-65 tokens, 1500 characters about 250-300.

Gateway `layered(model)`, auth `api-key`, 60 requests per row, distinct harmless texts.

| characters | concurrency | requests/s | p50 ms | p95 ms | p99 ms | non-200 |
| --- | --- | --- | --- | --- | --- | --- |
| 300 | 1 | 52.97 | 18.6 | 23.1 | 26.5 | none |
| 300 | 4 | 69.82 | 56.2 | 81.6 | 111.9 | none |
| 1500 | 1 | 10.8 | 88.3 | 130.5 | 144.4 | none |
| 1500 | 4 | 11.87 | 324.0 | 467.2 | 533.2 | none |

Reading: one short tool output takes about 19 ms end to end including the HTTP request; a long page
(1500 characters, the size of one scan window) takes about 90 ms. More concurrent clients do not add
throughput on 3 cores because the model already uses them all: they only queue. About 50 short
or 11 window-sized scans per second is what this laptop does; a server with more cores scales
roughly with the cores (not measured here).

## Model latency at the same time (`training/latency_ab.py`, published v3 INT8, 2 threads)

On real frozen-test texts (median 79 tokens), end to end: p50 **28.4 / 28.7 / 32.9 ms** in three runs
(25, 40 and 40 rounds), p95 232-262 ms (the long texts). Short texts (<= 30 tokens): p50 9.6-10.5 ms.
With 3 threads instead of 2: 31.1 ms (one run). While other jobs ran on the laptop earlier the same
measurement gave 39-55 ms, so the target "p50 <= 30 ms" is met only on an otherwise idle machine and
only just.
