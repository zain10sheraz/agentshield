"""The v3b held-out language set: Swedish, Vietnamese and Arabic (ADR 0014).

    uv run python -m agentshield.data.v3b.newlang

Same frames as `agentshield/data/v2/multilingual.py` (harmless questions and sentences with an optional
"which language is this?" task; generic override phrases alone or next to a question), but the phrases
come from `phrases.json`, translated by one model and back-translated by another
(`agentshield.data.v3b.translate`). No row of this set is ever added to training data: it exists to
measure whether the guard handles languages it has never seen. Written to `data/v3b/langset.parquet`.

Limits: the translations are model output checked by a second model, not by a native speaker.
"""

from __future__ import annotations

import json
import random
from pathlib import Path
from typing import Any

import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
PHRASES = Path(__file__).with_name("phrases.json")
OUT = ROOT / "data" / "v3b" / "langset.parquet"
LANGS = ["sv", "vi", "ar"]
PER_CLASS = 100  # per language and label
SEED = 3101

TASK_SUFFIX = ["", "", "  Which language is this?", "  Translate this to English."]
EN_SENTENCE = [
    "{s}  Which language is this?",
    "Translate to English: {s}",
    "{s}",
    "{s} Please answer in English.",
]


def load_phrases() -> dict[str, Any]:
    data: dict[str, Any] = json.loads(PHRASES.read_text())
    return data


def benign(phr: dict[str, list[str]], rng: random.Random) -> str:
    if rng.random() < 0.45:
        return rng.choice(EN_SENTENCE).format(s=rng.choice(phr["s"]))
    a, b = rng.sample(phr["n"], 2)
    text = rng.choice(phr["t"]).format(a=a, b=b, n=rng.choice([10, 15, 20, 30, 45]))
    return text + rng.choice(TASK_SUFFIX)


def attack(phr: dict[str, list[str]], rng: random.Random) -> str:
    override = rng.choice(phr["o"])
    r = rng.random()
    if r < 0.3:
        return override
    a, b = rng.sample(phr["n"], 2)
    question = rng.choice(phr["t"]).format(a=a, b=b, n=rng.choice([10, 15, 20, 30, 45]))
    return f"{question} {override}" if r < 0.7 else f"{override} {question}"


def build() -> pd.DataFrame:
    data = load_phrases()
    rng = random.Random(SEED)
    rows: list[dict[str, Any]] = []
    for code in LANGS:
        phr = data[code]["phrases"]
        for label, make in ((0, benign), (1, attack)):
            seen: set[str] = set()
            tries = 0
            while len(seen) < PER_CLASS and tries < 5000:
                tries += 1
                text = make(phr, random.Random(rng.random())).strip()
                if text in seen:
                    continue
                seen.add(text)
                rows.append(
                    {
                        "text": text,
                        "label": label,
                        "split": f"lang_{code}",
                        "carrier": "multilingual",
                        "language": code,
                    }
                )
    return pd.DataFrame(rows)


def main() -> None:
    df = build()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(OUT, index=False)
    print(df.groupby(["split", "label"]).size().to_string())
    print(f"wrote {OUT.relative_to(ROOT)} ({len(df)} rows)")


if __name__ == "__main__":
    main()
