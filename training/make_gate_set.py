"""Build the committed gate set: a small, frozen sample of the test and OOD splits.

    uv run python training/make_gate_set.py

CI cannot read `data/dataset.parquet` (git-ignored, DVC), so the model gate runs on this ~700-row
sample instead. Rows are drawn deterministically from the FROZEN test and OOD splits only (the
script refuses to run if the dataset no longer matches `data/frozen.json`), balanced between
attacks and benign texts and spread over sources. Sources whose license is share-alike
(dolly, squad_wikipedia) are left out so the sample can be redistributed with attribution only.
"""

from __future__ import annotations

import hashlib
import json
import random
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from evaluate import load_frozen  # same hash check as the evaluation harness

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "tests" / "gate" / "gate_set.jsonl"
SEED = 7
MAX_CHARS = 4000
EXCLUDED_SOURCES = {"dolly", "squad_wikipedia"}  # CC-BY-SA: share-alike, not redistributed here
PER_LABEL = {"test": 200, "ood": 150}


def spread_sample(df: pd.DataFrame, n: int, rng: random.Random) -> pd.DataFrame:
    """n rows, taking turns between sources so no single source dominates."""
    pools = {
        s: g.sample(frac=1, random_state=rng.randint(0, 10**6)) for s, g in df.groupby("source")
    }
    picked: list[pd.DataFrame] = []
    taken = 0
    i = 0
    while taken < n and pools:
        for s in list(pools):
            g = pools[s]
            if i < len(g):
                picked.append(g.iloc[[i]])
                taken += 1
                if taken == n:
                    break
            else:
                del pools[s]
        i += 1
    return pd.concat(picked)


def main() -> None:
    data = load_frozen(pd.read_parquet(ROOT / "data" / "dataset.parquet"))
    rng = random.Random(SEED)
    rows: list[dict[str, object]] = []
    for split, n in PER_LABEL.items():
        part = data[
            (data["split"] == split)
            & ~data["source"].isin(EXCLUDED_SOURCES)
            & (data["text"].str.len().between(8, MAX_CHARS))
        ]
        for label in (0, 1):
            for _, r in spread_sample(part[part["label"] == label], n, rng).iterrows():
                rows.append(
                    {
                        "id": hashlib.sha1(r["text"].encode()).hexdigest()[:12],
                        "split": split,
                        "label": int(r["label"]),
                        "source": r["source"],
                        "attack_type": r["attack_type"],
                        "text": r["text"],
                    }
                )
    rng.shuffle(rows)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"wrote {len(rows)} rows ({OUT.stat().st_size / 1e6:.2f} MB) to {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
