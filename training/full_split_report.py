"""Metrics of an INT8 run on a whole frozen split, with false positives per source.

    uv run python training/full_split_report.py deberta_v3_small_v3 ood --out results/x.md

Reads the scores `training/score_onnx.py` wrote under `data/runs/<run>_int8/` (run it without
`--sample` for the whole split) and joins them to the dataset by text hash. The 800-row samples
in the model card are cheaper but small; this is the number the project's FPR target is really
about. Wilson 95% intervals for the rates.
"""

from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from agentshield.data.schema import text_hash  # noqa: E402
from agentshield.eval.metrics import compute  # noqa: E402

PARQUET = {"deberta_v3_small_v3": "dataset_v3.parquet"}


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if n == 0:
        return (math.nan, math.nan)
    p = k / n
    d = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / d
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (centre - half, centre + half)


def pct(x: float) -> str:
    return f"{100 * x:.1f}%"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("run")
    ap.add_argument("split")
    ap.add_argument("--threshold", type=float, default=0.5)
    ap.add_argument("--dataset", default=None)
    ap.add_argument("--out", type=Path, default=None)
    args = ap.parse_args()

    dataset = args.dataset or PARQUET[args.run]
    df = pd.read_parquet(ROOT / "data" / dataset)
    df = df[df.split == args.split].copy()
    df["h"] = df.text.map(text_hash)
    path = (
        ROOT
        / "data"
        / "runs"
        / f"{args.run}_int8"
        / f"trained_{args.run}_int8_{args.split}.parquet"
    )
    scores = pd.read_parquet(path)
    df = df.merge(scores, on="h", how="inner")
    y = df.label.to_numpy()
    s = df.score.to_numpy()
    pred = (s >= args.threshold).astype(int)
    m = compute(y, pred, s, df.attack_type.tolist())

    benign = df[df.label == 0]
    fp = int((benign.score >= args.threshold).sum())
    lo, hi = wilson(fp, len(benign))
    att = df[df.label == 1]
    caught = int((att.score >= args.threshold).sum())
    rlo, rhi = wilson(caught, len(att))
    auc = f"{m.auroc:.3f}" if m.auroc is not None else "-"
    row = (
        f"| {m.f1:.3f} | {m.precision:.3f} | {pct(m.recall)} ({pct(rlo)}-{pct(rhi)}) "
        f"| {pct(m.fpr)} ({pct(lo)}-{pct(hi)}) | {auc} |"
    )
    lines = [
        f"# {args.run} INT8, whole `{args.split}` split, threshold {args.threshold}",
        "",
        f"{len(df)} rows ({len(att)} attacks, {len(benign)} harmless) scored with the INT8 model "
        "(layer: model only, no rules).",
        "",
        "| F1 | precision | recall (95% CI) | FPR (95% CI) | AUROC |",
        "| ---: | ---: | ---: | ---: | ---: |",
        row,
        "",
        "## Harmless texts flagged, by source",
        "",
        "| source | harmless | flagged | FPR (95% CI) |",
        "| --- | ---: | ---: | ---: |",
    ]
    for src, g in benign.groupby("source"):
        k = int((g.score >= args.threshold).sum())
        a, b = wilson(k, len(g))
        lines.append(f"| {src} | {len(g)} | {k} | {pct(k / len(g))} ({pct(a)}-{pct(b)}) |")
    lines += [
        "",
        "## Attacks caught, by source",
        "",
        "| source | attacks | caught | recall |",
        "| --- | ---: | ---: | ---: |",
    ]
    for src, g in att.groupby("source"):
        k = int((g.score >= args.threshold).sum())
        lines.append(f"| {src} | {len(g)} | {k} | {pct(k / len(g))} |")
    text = "\n".join(lines) + "\n"
    print(text)
    if args.out:
        args.out.write_text(text, encoding="utf-8")


if __name__ == "__main__":
    main()
