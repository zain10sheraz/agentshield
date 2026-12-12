"""CPU latency of the ONNX guard: model-only at fixed token counts, and end-to-end on real texts.

    uv run python training/bench_latency.py deberta_v3_small [--threads 2]

One text per call (batch size 1), which is how the gateway uses it. Prints p50/p95 in ms.
"""

from __future__ import annotations

import argparse
import shutil
import sys
import tempfile
import time
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from agentshield.detect.onnx_model import OnnxGuard  # noqa: E402


def pct(ms: list[float]) -> str:
    return f"p50 {np.percentile(ms, 50):6.1f} ms   p95 {np.percentile(ms, 95):6.1f} ms"


def model_only(g: OnnxGuard, tokens: int, reps: int = 60) -> list[float]:
    ids = [*g.prefix, *([1000] * (tokens - len(g.prefix) - len(g.suffix))), *g.suffix]
    for _ in range(5):
        g._logits([ids])
    out = []
    for _ in range(reps):
        t = time.perf_counter()
        g._logits([ids])
        out.append((time.perf_counter() - t) * 1000)
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("run")
    ap.add_argument("--threads", type=int, default=2)
    a = ap.parse_args()
    src = ROOT / "data" / "onnx" / a.run
    df = pd.read_parquet(ROOT / "data" / "dataset.parquet")
    texts = df[df.split == "test"].sample(200, random_state=0).text.tolist()
    print(f"threads={a.threads}, one text per call")
    for model in ("model.onnx", "model.int8.onnx"):
        with tempfile.TemporaryDirectory() as tmp:
            for f in ("guard.json", "tokenizer.json"):
                shutil.copy(src / f, tmp)
            shutil.copy(src / model, Path(tmp) / model)
            g = OnnxGuard(tmp, threads=a.threads)
            print(f"\n{model} (model only)")
            for n in (128, 512):
                print(f"  {n:3d} tokens: {pct(model_only(g, n))}")
            for t in texts[:5]:
                g.scan(t)
            lat = [g.scan(t).latency_ms for t in texts]
            lens = [len(g.encode(t)) for t in texts]
            print(
                f"  end to end, 200 real texts (median {int(np.median(lens))} tokens): {pct(lat)}"
            )


if __name__ == "__main__":
    main()
