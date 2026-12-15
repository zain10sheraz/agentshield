"""Score the v1, v2 and v3 INT8 guards on all three rounds' challenge sets (shipped thresholds).

    uv run python training/compare_v3.py data/onnx/deberta_v3_small_v1 \
        data/onnx/deberta_v3_small_v2 data/onnx/deberta_v3_small_v3

Sets, none trained on by any of the three models:
* `data/v3/challenge.parquet`  the surface families; `challenge_v3_unseen` uses variants of each
  family no training row has (alpaca / zephyr chat formats, SQL / Dockerfile comments, ...);
* `data/v2/challenge.parquet`  personas and languages (v2's generalisation check);
* `data/v1/challenge.parquet`  the v1 sets, as a regression check.
Each model is judged at the threshold in its `guard.json` (what ships). Scores are cached per model
and set in `data/v2/scores_*` (shared with `compare_v2.py`) and `data/v3/scores_*`.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from agentshield.detect.onnx_model import OnnxGuard  # noqa: E402
from training.compare_v2 import score  # noqa: E402

SETS = {
    "v3": ROOT / "data" / "v3" / "challenge.parquet",
    "v2": ROOT / "data" / "v2" / "challenge.parquet",
    "v1": ROOT / "data" / "v1" / "challenge.parquet",
}


def main(dirs_in: list[str]) -> None:
    dirs = {f"v{i + 1}": Path(d) for i, d in enumerate(dirs_in)}
    names = list(dirs)
    thr = {k: float(OnnxGuard(d).threshold) for k, d in dirs.items()}
    lines = [
        "# Challenge sets: " + " vs ".join(names) + " (INT8 guards, shipped thresholds)",
        "",
        "Thresholds: " + ", ".join(f"{k} {thr[k]:.4f}" for k in names) + ". No row was seen in "
        "training by any of these models.",
    ]
    for key, path in SETS.items():
        ch = pd.read_parquet(path).reset_index(drop=True)
        flags = {k: score(d, key, ch) >= thr[k] for k, d in dirs.items()}
        lines += [
            "",
            f"## `{path.relative_to(ROOT)}`",
            "",
            "| set | metric | " + " | ".join(names) + " |",
            "|---|---|" + "---|" * len(names),
        ]
        for split in sorted(ch["split"].unique()):
            part = ch[ch["split"] == split]
            for name, label in (("attacks caught", 1), ("benign wrongly flagged", 0)):
                sub = part[part["label"] == label]
                if not len(sub):
                    continue
                idx = sub.index.to_numpy()
                cells = " | ".join(f"{flags[k][idx].mean():.1%}" for k in names)
                lines.append(f"| {split} (n={len(sub)}) | {name} | {cells} |")
        if key == "v3":
            for label, title in ((1, "Attacks caught"), (0, "Benign wrongly flagged")):
                sub = ch[(ch["label"] == label)]
                lines += [
                    "",
                    f"### {title}, by family and kind",
                    "",
                    "| family | kind | n | " + " | ".join(names) + " |",
                    "|---|---|---|" + "---|" * len(names),
                ]
                for (fam, split), g in sub.groupby(["carrier", "split"]):
                    idx = g.index.to_numpy()
                    cells = " | ".join(f"{flags[k][idx].mean():.1%}" for k in names)
                    kind = "unseen variants" if split.endswith("unseen") else "seen variants"
                    lines.append(f"| {fam} | {kind} | {len(g)} | {cells} |")
    out = ROOT / "results" / "v3_challenge.md"
    out.write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main(sys.argv[1:])
