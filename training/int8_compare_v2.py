"""v2 vs v1 vs v0 on the same frozen-split sample (INT8 and PyTorch); writes results/v2_int8.md.

    uv run python training/int8_compare_v2.py 800

Scores come from `training/score_onnx.py --sample N` (v1, v2) and the full-split INT8 scores of
v0 (Day 7), joined on the text hash so every row of the table is the same set of texts. `own` is
each model's calibrated INT8 threshold, `0.5` a fixed threshold. Test and OOD rows are the frozen
splits, identical in every dataset version.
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
INT8_NAME = {"v0": "deberta_v3_small", "v1": "deberta_v3_small_v1", "v2": "deberta_v3_small_v2"}


def threshold(tag: str) -> float:
    path = ROOT / "data" / "onnx" / INT8_NAME[tag] / "guard.json"
    return float(json.loads(path.read_text())["threshold"])


def int8_scores(tag: str, split: str, n: int) -> pd.DataFrame:
    run = INT8_NAME[tag]
    d = RUNS / f"{run}_int8"
    full = d / f"trained_{run}_int8_{split}.parquet"
    path = full if full.exists() else d / f"trained_{run}_int8_{split}_sample{n}.parquet"
    return pd.read_parquet(path).rename(columns={"score": f"{tag}_int8"})


def pytorch_scores(tag: str, split: str) -> pd.DataFrame:
    run = INT8_NAME[tag]
    return pd.read_parquet(RUNS / run / f"trained_{run}_{split}.parquet").rename(
        columns={"score": f"{tag}_pt"}
    )


def metrics(df: pd.DataFrame, col: str, thr: float) -> dict[str, float]:
    m = compute(df["label"], (df[col] >= thr).astype(int), df[col], df["attack_type"])
    return {"f1": m.f1, "fpr": m.fpr, "recall": m.recall}


def main(n: int) -> None:
    data = pd.read_parquet(ROOT / "data" / "dataset_v2.parquet")
    thr = {t: threshold(t) for t in INT8_NAME}
    lines = [
        f"# v2 vs v1 vs v0, INT8, on the same {n}-row seeded samples of the frozen splits",
        "",
        "Same rows in every row of a split (joined on the text hash). `own` = each model's "
        f"calibrated threshold (v0 {thr['v0']:.3f}, v1 {thr['v1']:.3f}, v2 {thr['v2']:.3f}); "
        "`0.5` = a fixed threshold. Samples are small: differences under about a point of F1 or "
        "two points of FPR are noise.",
        "",
        "| split | model | threshold | F1 | FPR | recall |",
        "| --- | --- | --- | ---: | ---: | ---: |",
    ]
    for split in ("test", "ood"):
        part = data[data.split == split].copy()
        part["h"] = part["text"].map(text_hash)
        d = part
        for tag in ("v0", "v1", "v2"):
            d = d.merge(int8_scores(tag, split, n), on="h")
        for tag in ("v1", "v2"):
            d = d.merge(pytorch_scores(tag, split), on="h")
        for name, col, t in (
            ("v0 INT8", "v0_int8", thr["v0"]),
            ("v1 INT8", "v1_int8", thr["v1"]),
            ("v2 INT8", "v2_int8", thr["v2"]),
            ("v1 INT8", "v1_int8", 0.5),
            ("v2 INT8", "v2_int8", 0.5),
            ("v1 PyTorch", "v1_pt", 0.5),
            ("v2 PyTorch", "v2_pt", 0.5),
        ):
            m = metrics(d, col, t)
            label = "own" if t != 0.5 else "0.5"
            lines.append(
                f"| {split} (n={len(d)}) | {name} | {label} ({t:.3f}) "
                f"| {m['f1']:.3f} | {m['fpr']:.1%} | {m['recall']:.1%} |"
            )
    out = ROOT / "results" / "v2_int8.md"
    out.write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main(int(sys.argv[1]))
