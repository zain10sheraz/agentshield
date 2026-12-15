# CPU latency, INT8 guards, alternating measurement

2 threads, one text per call, ms. Machine: see the model card. Each guard is timed in turn on the same input, round after round.

| input | metric | v2 | v3 |
|---|---|---|---|
| 64 tokens, model only | p50 | 38.4 | 38.5 |
| 64 tokens, model only | p95 | 58.0 | 66.1 |
| 128 tokens, model only | p50 | 85.8 | 86.2 |
| 128 tokens, model only | p95 | 122.1 | 120.7 |
| 512 tokens, model only | p50 | 425.7 | 416.7 |
| 512 tokens, model only | p95 | 473.4 | 459.5 |
| real test texts (median 79 tokens), end to end | p50 | 45.7 | 54.4 |
| real test texts (median 79 tokens), end to end | p95 | 328.9 | 356.5 |
| short texts (n=30, <= 30 tokens), end to end | p50 | 14.1 | 13.5 |
| short texts (n=30, <= 30 tokens), end to end | p95 | 23.5 | 23.4 |
