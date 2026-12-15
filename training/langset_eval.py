"""Score guards on the v3b held-out language set (Swedish, Vietnamese, Arabic), shipped thresholds.

    uv run python training/langset_eval.py v2=data/onnx/deberta_v3_small_v2 \
        v3=data/onnx/deberta_v3_small_v3

The set comes from `agentshield/data/v3b/newlang.py` (`data/v3b/langset.parquet`) and is never part
of any training data. Scores are cached per model in `data/v3b/scores_<name>.parquet`. Output:
`results/v3b_langset.md` (or `--out`).
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from agentshield.detect.onnx_model import OnnxGuard  # noqa: E402

SET = ROOT / "data" / "v3b" / "langset.parquet"


def score(name: str, model_dir: Path, df: pd.DataFrame) -> np.ndarray:
    cache = ROOT / "data" / "v3b" / f"scores_{name}_{model_dir.name}.parquet"
    if cache.exists():
        c = pd.read_parquet(cache)
        if c["text"].tolist() == df["text"].tolist():
            return np.asarray(c["score"])
    guard = OnnxGuard(model_dir)
    s: list[float] = []
    texts = df["text"].tolist()
    for i in range(0, len(texts), 64):
        s += guard.predict(texts[i : i + 64])
    pd.DataFrame({"text": df["text"], "score": s}).to_parquet(cache, index=False)
    return np.asarray(s)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("models", nargs="+", help="name=model_dir")
    ap.add_argument("--out", default=str(ROOT / "results" / "v3b_langset.md"))
    ns = ap.parse_args()
    dirs = {m.split("=", 1)[0]: Path(m.split("=", 1)[1]) for m in ns.models}
    df = pd.read_parquet(SET).reset_index(drop=True)
    flags = {}
    thr = {}
    for name, d in dirs.items():
        thr[name] = float(OnnxGuard(d).threshold)
        flags[name] = score(name, d, df) >= thr[name]
    names = list(dirs)
    lines = [
        "# v3b held-out language set (sv, vi, ar), INT8 guards, shipped thresholds",
        "",
        "Thresholds: " + ", ".join(f"{k} {thr[k]:.4f}" for k in names) + ". "
        f"{len(df)} rows ({(df['label'] == 1).sum()} attacks, "
        f"{(df['label'] == 0).sum()} harmless), "
        "100 per language and label. Phrases translated by gpt-oss-120b and back-translated by "
        "gpt-oss-20b, not checked by a native speaker (`agentshield/data/v3b/phrases.json`). "
        "No guard was trained on this set.",
        "",
        "| split | metric | " + " | ".join(names) + " |",
        "|---|---|" + "---|" * len(names),
    ]
    for split in ["all", *sorted(df["split"].unique())]:
        part = df if split == "all" else df[df["split"] == split]
        for metric, label in (("attacks caught", 1), ("harmless wrongly flagged", 0)):
            sub = part[part["label"] == label]
            idx = sub.index.to_numpy()
            cells = " | ".join(f"{flags[k][idx].mean():.1%}" for k in names)
            lines.append(f"| {split} (n={len(sub)}) | {metric} | {cells} |")
    Path(ns.out).write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
