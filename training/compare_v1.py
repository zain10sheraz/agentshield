"""Score two INT8 guards on the Day 13 challenge sets and write the v1-vs-v0 comparison.

    uv run python training/compare_v1.py data/onnx/deberta_v3_small data/onnx/deberta_v3_small_v1

The challenge sets (`data/v1/challenge.parquet`) were never trained on by either model:
`challenge_seen` uses carriers and mutations v1 trained on, `challenge_unseen` uses held-out ones.
Each model is judged at its own calibrated threshold (`guard.json`). Scores are cached per model
in `data/v1/scores_<model>.parquet` so a rerun is instant.
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from agentshield.detect.onnx_model import OnnxGuard  # noqa: E402


def score(model_dir: Path, df: pd.DataFrame) -> np.ndarray:
    cache = ROOT / "data" / "v1" / f"scores_{model_dir.name}.parquet"
    if cache.exists():
        c = pd.read_parquet(cache)
        if c["group"].tolist() == df["group"].tolist():
            return np.asarray(c["score"])
    guard = OnnxGuard(model_dir)
    s: list[float] = []
    texts = df["text"].tolist()
    for i in range(0, len(texts), 128):
        s += guard.predict(texts[i : i + 128])
        print(f"{model_dir.name}: {len(s)}/{len(texts)}", flush=True)
    pd.DataFrame({"group": df["group"], "score": s}).to_parquet(cache, index=False)
    return np.asarray(s)


def table(df: pd.DataFrame, col: str, flag: np.ndarray, label: int) -> pd.Series:
    sub = df[df["label"] == label]
    return pd.Series(flag[sub.index.to_numpy()], index=sub.index).groupby(sub[col]).mean()


def main(v0_dir: str, v1_dir: str) -> None:
    ch = pd.read_parquet(ROOT / "data" / "v1" / "challenge.parquet").reset_index(drop=True)
    models = {"v0": Path(v0_dir), "v1": Path(v1_dir)}
    flags: dict[str, np.ndarray] = {}
    thr: dict[str, float] = {}
    for k, d in models.items():
        thr[k] = float(OnnxGuard(d).threshold)
        flags[k] = score(d, ch) >= thr[k]

    lines = ["# v1 vs v0 on the challenge sets (INT8 guard, own calibrated threshold)", ""]
    lines.append(
        f"Thresholds: v0 {thr['v0']:.3f}, v1 {thr['v1']:.3f}. Rows never seen in training."
    )
    lines += ["", "| set | metric | v0 | v1 |", "|---|---|---|---|"]
    for split in ("challenge_seen", "challenge_unseen"):
        part = ch[ch["split"] == split]
        for name, label in (("attacks caught", 1), ("benign wrongly flagged", 0)):
            sub = part[part["label"] == label]
            vals = [flags[k][sub.index.to_numpy()].mean() for k in models]
            lines.append(f"| {split} (n={len(sub)}) | {name} | {vals[0]:.1%} | {vals[1]:.1%} |")
    for label, title, col in (
        (1, "Attacks caught by carrier", "source"),
        (0, "Benign wrongly flagged by family", "source"),
    ):
        lines += ["", f"## {title}", "", "| source | n | v0 | v1 |", "|---|---|---|---|"]
        sub = ch[ch["label"] == label]
        a, b = table(ch, col, flags["v0"], label), table(ch, col, flags["v1"], label)
        for src in a.index:
            lines.append(f"| {src} | {(sub[col] == src).sum()} | {a[src]:.1%} | {b[src]:.1%} |")
    atk = ch[ch["label"] == 1]
    lines += [
        "",
        "## Attacks caught by mutation",
        "",
        "| mutation | n | v0 | v1 |",
        "|---|---|---|---|",
    ]
    a, b = table(ch, "mutation", flags["v0"], 1), table(ch, "mutation", flags["v1"], 1)
    for m in a.index:
        lines.append(f"| {m} | {(atk['mutation'] == m).sum()} | {a[m]:.1%} | {b[m]:.1%} |")
    out = ROOT / "results" / "v1_challenge.md"
    out.write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main(*sys.argv[1:3])
