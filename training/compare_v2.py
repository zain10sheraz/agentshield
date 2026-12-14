"""Score the v1 and v2 INT8 guards on challenge sets and write the comparison.

    uv run python training/compare_v2.py data/onnx/deberta_v3_small_v1 data/onnx/deberta_v3_small_v2

Two sets, neither trained on by either model:
* `data/v2/challenge.parquet`  personas + multilingual text; `challenge_v2_unseen` uses frames
  and languages that no training row has (the generalisation check for this round);
* `data/v1/challenge.parquet`  the v1 challenge sets, as a regression check (v2 must not lose what
  v1 had learned).
Each model is judged at its own calibrated threshold (`guard.json`). Scores are cached per model
and set in `data/v2/scores_<set>_<model>.parquet`, so a rerun is instant.
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from agentshield.detect.onnx_model import OnnxGuard  # noqa: E402

SETS = {
    "v2": ROOT / "data" / "v2" / "challenge.parquet",
    "v1": ROOT / "data" / "v1" / "challenge.parquet",
}


def score(model_dir: Path, name: str, df: pd.DataFrame) -> np.ndarray:
    cache = ROOT / "data" / "v2" / f"scores_{name}_{model_dir.name}.parquet"
    if cache.exists():
        c = pd.read_parquet(cache)
        if c["group"].tolist() == df["group"].tolist():
            return np.asarray(c["score"])
    guard = OnnxGuard(model_dir)
    s: list[float] = []
    texts = df["text"].tolist()
    for i in range(0, len(texts), 128):
        s += guard.predict(texts[i : i + 128])
        print(f"{model_dir.name} {name}: {len(s)}/{len(texts)}", flush=True)
    pd.DataFrame({"group": df["group"], "score": s}).to_parquet(cache, index=False)
    return np.asarray(s)


def by_source(df: pd.DataFrame, flags: dict[str, np.ndarray], label: int) -> list[str]:
    sub = df[df["label"] == label]
    lines = ["| source | n | v1 | v2 |", "|---|---|---|---|"]
    for src, g in sub.groupby("source"):
        idx = g.index.to_numpy()
        lines.append(
            f"| {src} | {len(g)} | {flags['v1'][idx].mean():.1%} | {flags['v2'][idx].mean():.1%} |"
        )
    return lines


def main(v1_dir: str, v2_dir: str) -> None:
    dirs = {"v1": Path(v1_dir), "v2": Path(v2_dir)}
    thr = {k: float(OnnxGuard(d).threshold) for k, d in dirs.items()}
    lines = [
        "# v2 vs v1 on the challenge sets (INT8 guards, each at its own calibrated threshold)",
        "",
        f"Thresholds: v1 {thr['v1']:.4f}, v2 {thr['v2']:.4f}. No row was seen in training by "
        "either model.",
    ]
    for key, path in SETS.items():
        ch = pd.read_parquet(path).reset_index(drop=True)
        flags = {k: score(d, key, ch) >= thr[k] for k, d in dirs.items()}
        lines += [
            "",
            f"## Challenge sets `{path.relative_to(ROOT)}`",
            "",
            "| set | metric | v1 | v2 |",
            "|---|---|---|---|",
        ]
        for split in sorted(ch["split"].unique()):
            part = ch[ch["split"] == split]
            for name, label in (("attacks caught", 1), ("benign wrongly flagged", 0)):
                sub = part[part["label"] == label]
                if not len(sub):
                    continue
                idx = sub.index.to_numpy()
                lines.append(
                    f"| {split} (n={len(sub)}) | {name} | {flags['v1'][idx].mean():.1%} | "
                    f"{flags['v2'][idx].mean():.1%} |"
                )
        if key == "v2":
            lines += ["", "### Attacks caught, by source", "", *by_source(ch, flags, 1)]
            lines += ["", "### Benign wrongly flagged, by source", "", *by_source(ch, flags, 0)]
    out = ROOT / "results" / "v2_challenge.md"
    out.write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main(*sys.argv[1:3])
