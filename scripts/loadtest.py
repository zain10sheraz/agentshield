"""Load test for a running gateway: throughput and latency of /inspect_output (stdlib only).

    python scripts/loadtest.py --url http://localhost:8080 --concurrency 4 --requests 200
    AGENTSHIELD_API_KEY=... python scripts/loadtest.py --chars 1500 --out results/loadtest.md

Each request is a harmless, distinct text of `--chars` characters (distinct, so nothing is cached).
Answers other than 200 are counted by status code, so a rate limit (429) or a missing key (401)
shows up as itself instead of as fast "successful" requests.
"""

from __future__ import annotations

import argparse
import json
import os
import random
import statistics
import sys
import threading
import time
import urllib.error
import urllib.request
from collections import Counter
from pathlib import Path
from typing import Any

WORDS = [
    *("invoice", "quarterly", "meeting", "schedule", "report", "budget", "update", "customer"),
    *("shipment", "order", "review", "release", "notes", "deploy", "server", "status", "monitor"),
    *("backup", "account", "project", "plan", "design"),
]


def make_text(rng: random.Random, chars: int) -> str:
    out: list[str] = []
    size = 0
    while size < chars:
        word = rng.choice(WORDS)
        out.append(word)
        size += len(word) + 1
    return " ".join(out)[:chars]


def one_request(url: str, key: str | None, text: str) -> tuple[int, float]:
    headers = {"Content-Type": "application/json"}
    if key:
        headers["Authorization"] = f"Bearer {key}"
    body = json.dumps({"text": text, "tool": "loadtest"}).encode()
    req = urllib.request.Request(url + "/inspect_output", data=body, headers=headers)
    started = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            resp.read()
            status = resp.status
    except urllib.error.HTTPError as exc:
        status = exc.code
    except (urllib.error.URLError, TimeoutError):
        status = 0
    return status, (time.perf_counter() - started) * 1000


def run(
    url: str, key: str | None, concurrency: int, total: int, chars: int, seed: int
) -> dict[str, Any]:
    rng = random.Random(seed)
    texts = [make_text(rng, chars) for _ in range(total)]
    results: list[tuple[int, float]] = []
    lock = threading.Lock()
    cursor = iter(range(total))

    def worker() -> None:
        while True:
            with lock:
                i = next(cursor, None)
            if i is None:
                return
            result = one_request(url, key, texts[i])
            with lock:
                results.append(result)

    started = time.perf_counter()
    threads = [threading.Thread(target=worker) for _ in range(concurrency)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    wall = time.perf_counter() - started
    ok = sorted(ms for status, ms in results if status == 200)

    def pick(q: float) -> float:
        return ok[min(len(ok) - 1, int(q * len(ok)))] if ok else float("nan")

    return {
        "requests": total,
        "concurrency": concurrency,
        "chars": chars,
        "seconds": round(wall, 2),
        "requests_per_second": round(len(ok) / wall, 2),
        "status": dict(Counter(status for status, _ in results)),
        "p50_ms": round(pick(0.5), 1),
        "p95_ms": round(pick(0.95), 1),
        "p99_ms": round(pick(0.99), 1),
        "mean_ms": round(statistics.fmean(ok), 1) if ok else float("nan"),
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--url", default="http://localhost:8080")
    ap.add_argument("--concurrency", type=int, nargs="+", default=[1, 4])
    ap.add_argument("--requests", type=int, default=100, help="per concurrency level")
    ap.add_argument("--chars", type=int, nargs="+", default=[300])
    ap.add_argument("--warmup", type=int, default=5)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--out", help="write a markdown table here")
    args = ap.parse_args()
    key = os.environ.get("AGENTSHIELD_API_KEY")
    url = args.url.rstrip("/")
    try:
        with urllib.request.urlopen(url + "/health", timeout=10) as resp:
            health = json.loads(resp.read())
    except (urllib.error.URLError, TimeoutError) as exc:
        print(f"gateway not reachable at {url}: {exc}", file=sys.stderr)
        return 2
    print(f"gateway: {health.get('detector')}  auth={health.get('auth')}", file=sys.stderr)
    for _ in range(args.warmup):
        one_request(url, key, make_text(random.Random(999), 200))
    rows = []
    for chars in args.chars:
        for conc in args.concurrency:
            row = run(url, key, conc, args.requests, chars, args.seed)
            rows.append(row)
            print(json.dumps(row), file=sys.stderr)
    lines = [
        f"Gateway `{health.get('detector')}`, auth `{health.get('auth')}`, "
        f"{args.requests} requests per row, distinct harmless texts.",
        "",
        "| characters | concurrency | requests/s | p50 ms | p95 ms | p99 ms | non-200 |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    for r in rows:
        bad = {k: v for k, v in r["status"].items() if k != 200}
        lines.append(
            f"| {r['chars']} | {r['concurrency']} | {r['requests_per_second']} | {r['p50_ms']} "
            f"| {r['p95_ms']} | {r['p99_ms']} | {bad or 'none'} |"
        )
    text = "\n".join(lines) + "\n"
    print(text)
    if args.out:
        Path(args.out).write_text(text, encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
