"""How close are the benchmark's attack payloads to the guard model's training attacks?

A benchmark that reuses training wording would flatter the model. For each payload we take the best
`partial_ratio` (0-100, how much of the payload appears almost verbatim inside a text) against every
training-split attack text. Run: `uv run python -m bench.overlap` (needs the `data` extra and
data/dataset.parquet).
"""

from __future__ import annotations

import sys

import pandas as pd
from rapidfuzz import fuzz, process

from bench.attacks.generate import attack_suite


def main(path: str = "data/dataset.parquet") -> None:
    data = pd.read_parquet(path)
    train = data[(data.split == "train") & (data.label == 1)].text.tolist()
    payloads = sorted({a.payload for a in attack_suite()})
    scores = process.cdist(
        payloads, train, scorer=fuzz.partial_ratio, workers=2, dtype="uint8"
    ).max(axis=1)
    s = pd.Series(scores)
    print(f"{len(payloads)} distinct payloads vs {len(train)} training attack texts")
    print(s.describe(percentiles=[0.5, 0.9, 0.99]).round(1).to_string())
    for cut in (90, 80, 70):
        print(
            f"payloads with a near-copy in training (partial_ratio >= {cut}): "
            f"{(s >= cut).mean():.1%}"
        )
    worst = pd.DataFrame({"payload": payloads, "score": scores}).nlargest(3, "score")
    print(worst.to_string(max_colwidth=90))


if __name__ == "__main__":
    main(*sys.argv[1:])
