"""v3 vs v2 vs v1 vs v0, INT8, on the same seeded frozen-split samples; writes results/v3_int8.md.

    uv run python training/int8_compare_v3.py 800

Same method as `int8_compare_v2.py` (scores from `training/score_onnx.py --sample N`, joined on the
text hash, each model at the threshold in its `guard.json`). The frozen test and OOD rows are the
same in every dataset version, so the four models are scored on identical texts.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from agentshield.data.schema import text_hash  # noqa: E402
from training import int8_compare_v2 as base  # noqa: E402

base.INT8_NAME["v3"] = "deberta_v3_small_v3"
TAGS = ("v0", "v1", "v2", "v3")


def main(n: int) -> None:
    data = pd.read_parquet(ROOT / "data" / "dataset_v3.parquet")
    thr = {t: base.threshold(t) for t in TAGS}
    lines = [
        f"# v3 vs v2 vs v1 vs v0, INT8, on the same {n}-row seeded samples of the frozen splits",
        "",
        "Every model at the threshold in its `guard.json` ("
        + ", ".join(f"{t} {thr[t]:.3f}" for t in TAGS)
        + "). Same texts in every row of a split. Samples are small: differences under about a "
        "point of F1 or two points of FPR are noise (a training seed moves OOD F1 by ~0.04).",
        "",
        "| split | model | F1 | FPR | recall |",
        "| --- | --- | ---: | ---: | ---: |",
    ]
    for split in ("test", "ood"):
        part = data[data.split == split].copy()
        part["h"] = part["text"].map(text_hash)
        d = part
        for tag in TAGS:
            d = d.merge(base.int8_scores(tag, split, n), on="h")
        for tag in TAGS:
            m = base.metrics(d, f"{tag}_int8", thr[tag])
            lines.append(
                f"| {split} (n={len(d)}) | {tag} INT8 | {m['f1']:.3f} | {m['fpr']:.1%} "
                f"| {m['recall']:.1%} |"
            )
    out = ROOT / "results" / "v3_int8.md"
    out.write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main(int(sys.argv[1]))
