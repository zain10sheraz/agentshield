"""Alternating CPU latency comparison of INT8 guards (so machine load hits all of them alike).

    uv run python training/latency_ab.py v2=data/onnx/deberta_v3_small_v2 \
        v3=data/onnx/deberta_v3_small_v3

One text per call, 2 threads. For each input every guard is timed in turn, round after round, so a
noisy moment hurts all of them, not one. Prints p50 / p95 for model-only inputs of fixed token
counts and for end-to-end scans of real frozen-test texts (median ~90 tokens) and of short texts
(<= 30 tokens). Writes `results/latency_ab.md` (or `--out`).
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from agentshield.detect.onnx_model import OnnxGuard  # noqa: E402


def pct(ms: list[float], q: float) -> float:
    return float(np.percentile(ms, q))


def fixed(g: OnnxGuard, tokens: int) -> list[int]:
    return [*g.prefix, *([1000] * (tokens - len(g.prefix) - len(g.suffix))), *g.suffix]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("models", nargs="+", help="name=model_dir")
    ap.add_argument("--threads", type=int, default=2)
    ap.add_argument("--rounds", type=int, default=40)
    ap.add_argument("--out", default=str(ROOT / "results" / "latency_ab.md"))
    ns = ap.parse_args()
    guards = {
        m.split("=", 1)[0]: OnnxGuard(Path(m.split("=", 1)[1]), threads=ns.threads)
        for m in ns.models
    }
    names = list(guards)
    df = pd.read_parquet(ROOT / "data" / "dataset.parquet")
    test = df[df.split == "test"].sample(120, random_state=0).text.tolist()
    first = next(iter(guards.values()))
    short = [t for t in test if len(first.encode(t)) <= 30][:40]
    lens = [len(first.encode(t)) for t in test]

    rows: list[tuple[str, dict[str, list[float]]]] = []
    for tokens in (64, 128, 512):
        times: dict[str, list[float]] = {n: [] for n in names}
        for g in guards.values():
            for _ in range(3):
                g._logits([fixed(g, tokens)])
        for _ in range(ns.rounds if tokens < 512 else max(10, ns.rounds // 3)):
            for n, g in guards.items():
                t = time.perf_counter()
                g._logits([fixed(g, tokens)])
                times[n].append((time.perf_counter() - t) * 1000)
        rows.append((f"{tokens} tokens, model only", times))
    for label, texts in ((f"real test texts (median {int(np.median(lens))} tokens)", test),
                         (f"short texts (n={len(short)}, <= 30 tokens)", short)):  # fmt: skip
        times = {n: [] for n in names}
        for g in guards.values():
            for t in texts[:5]:
                g.scan(t)
        for t in texts:
            for n, g in guards.items():
                times[n].append(g.scan(t).latency_ms)
        rows.append((f"{label}, end to end", times))

    lines = [
        "# CPU latency, INT8 guards, alternating measurement",
        "",
        f"{ns.threads} threads, one text per call, ms. Machine: see the model card. Each guard is "
        "timed in turn on the same input, round after round.",
        "",
        "| input | metric | " + " | ".join(names) + " |",
        "|---|---|" + "---|" * len(names),
    ]
    for label, times in rows:
        for metric, q in (("p50", 50), ("p95", 95)):
            lines.append(
                f"| {label} | {metric} | "
                + " | ".join(f"{pct(times[n], q):.1f}" for n in names)
                + " |"
            )
    Path(ns.out).write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
