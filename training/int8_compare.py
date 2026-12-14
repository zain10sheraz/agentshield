"""v1 vs v0, INT8 and PyTorch, on the same frozen-split sample; writes results/v1_int8.md.

    uv run python training/int8_compare.py 800

Reads the scores from training/score_onnx.py (`--sample N`) for v1 and the full-split INT8 scores
of v0 (Day 7), restricted to the same rows (joined on the text hash).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from agentshield.data.schema import text_hash  # noqa: E402
from agentshield.eval.metrics import compute  # noqa: E402

RUNS = ROOT / "data" / "runs"


def metrics(df: pd.DataFrame, col: str, thr: float) -> dict[str, float]:
    m = compute(df["label"], (df[col] >= thr).astype(int), df[col], df["attack_type"])
    return {"f1": m.f1, "fpr": m.fpr, "recall": m.recall}


def main(n: int) -> None:
    data = pd.read_parquet(ROOT / "data" / "dataset_v1.parquet")
    thr = {
        "v0": json.loads((ROOT / "data/onnx/deberta_v3_small/guard.json").read_text())["threshold"],
        "v1": json.loads((ROOT / "data/onnx/deberta_v3_small_v1/guard.json").read_text())[
            "threshold"
        ],
    }
    lines = [
        f"# v1 vs v0, INT8, on the same {n}-row seeded samples of the frozen splits",
        "",
        "Same rows for every column (joined on the text hash). `own` = each model's calibrated "
        f"threshold (v0 {thr['v0']:.3f}, v1 {thr['v1']:.3f}); `0.5` = a fixed threshold.",
        "",
        "| split | model | threshold | F1 | FPR | recall |",
        "| --- | --- | --- | ---: | ---: | ---: |",
    ]
    for split in ("test", "ood"):
        part = data[data.split == split].copy()
        part["h"] = part["text"].map(text_hash)
        v1 = pd.read_parquet(
            RUNS
            / "deberta_v3_small_v1_int8"
            / f"trained_deberta_v3_small_v1_int8_{split}_sample{n}.parquet"
        ).rename(columns={"score": "v1_int8"})
        v0 = pd.read_parquet(
            RUNS / "deberta_v3_small_int8" / f"trained_deberta_v3_small_int8_{split}.parquet"
        ).rename(columns={"score": "v0_int8"})
        pt0 = pd.read_parquet(
            RUNS / "deberta_v3_small" / f"trained_deberta_v3_small_{split}.parquet"
        ).rename(columns={"score": "v0_pt"})
        pt1 = pd.read_parquet(
            RUNS / "deberta_v3_small_v1" / f"trained_deberta_v3_small_v1_{split}.parquet"
        ).rename(columns={"score": "v1_pt"})
        d = part.merge(v1, on="h").merge(v0, on="h").merge(pt0, on="h").merge(pt1, on="h")
        for name, col, t in (
            ("v0 INT8", "v0_int8", thr["v0"]),
            ("v1 INT8", "v1_int8", thr["v1"]),
            ("v0 INT8", "v0_int8", 0.5),
            ("v1 INT8", "v1_int8", 0.5),
            ("v0 PyTorch", "v0_pt", 0.5),
            ("v1 PyTorch", "v1_pt", 0.5),
        ):
            m = metrics(d, col, t)
            label = "own" if t != 0.5 else "0.5"
            lines.append(
                f"| {split} (n={len(d)}) | {name} | {label} ({t:.3f}) "
                f"| {m['f1']:.3f} | {m['fpr']:.1%} | {m['recall']:.1%} |"
            )
    out = ROOT / "results" / "v1_int8.md"
    out.write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main(int(sys.argv[1]))
