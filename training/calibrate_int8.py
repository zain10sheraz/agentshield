"""Calibrate the INT8 model's threshold on the validation split and write guard.json.

    uv run python training/calibrate_int8.py deberta_v3_small_v1 [--rows 2400]

INT8 scores are not distributed like the PyTorch ones (Day 7: 0.266 vs 0.0187 for v0), so the
threshold is chosen on INT8 scores: the smallest one with FPR <= 3% on benign validation rows.
Scoring the whole split takes ~40 min on this CPU, so a seeded random sample is used (stated in
the output). Test and OOD are never used. Scores are cached in data/runs/<run>_int8/.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from agentshield.detect.onnx_model import OnnxGuard  # noqa: E402
from agentshield.eval.metrics import threshold_for_fpr  # noqa: E402

PARQUET = {"v1": "dataset.parquet", "v2": "dataset_v1.parquet", "v3": "dataset_v2.parquet"}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("run")
    ap.add_argument("--rows", type=int, default=2400)
    args = ap.parse_args()
    cfg = yaml.safe_load((ROOT / "configs" / "train.yaml").read_text())
    target = float(cfg["threshold"]["target_fpr"])
    version = str(cfg["runs"][args.run].get("dataset", "v1"))
    val = pd.read_parquet(ROOT / "data" / PARQUET[version])
    val = val[val.split == "val"]
    val = val.sample(min(args.rows, len(val)), random_state=7).reset_index(drop=True)

    out_dir = ROOT / "data" / "runs" / f"{args.run}_int8"
    out_dir.mkdir(parents=True, exist_ok=True)
    cache = out_dir / f"calibration_{len(val)}.parquet"
    model_dir = ROOT / "data" / "onnx" / args.run
    if cache.exists():
        val["score"] = pd.read_parquet(cache)["score"].to_numpy()
    else:
        guard = OnnxGuard(model_dir)
        scores: list[float] = []
        texts = val["text"].tolist()
        for i in range(0, len(texts), 64):
            scores += guard.predict(texts[i : i + 64])
            print(f"{len(scores)}/{len(texts)}", flush=True)
        val["score"] = scores
        val[["score"]].to_parquet(cache, index=False)

    thr = threshold_for_fpr(val["label"].tolist(), val["score"].tolist(), target)
    flagged = val["score"] >= thr
    ben = val["label"] == 0
    print(
        f"benign rows {int(ben.sum())}, FPR {flagged[ben].mean():.3%}, "
        f"recall {flagged[~ben].mean():.3%}, threshold {thr:.6f}"
    )
    (model_dir / "guard.json").write_text(
        json.dumps({"threshold": round(thr, 6), "max_length": 512, "head_tokens": 128})
    )


if __name__ == "__main__":
    main()
