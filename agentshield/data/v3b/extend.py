"""Dataset v3b: dataset v3 plus nine training languages and four surface families (ADR 0014, step 1).

    uv run python -m agentshield.data.v3b.extend

Inputs: `data/dataset_v3.parquet` (its test and OOD rows are the frozen evaluation sets and stay
byte-identical). Output: `data/dataset_v3b.parquet` and `data/v3b_report.md` / `data/v3b_stats.json`.

What is added:
* nine training languages (`langs.py`: Polish, Turkish, Indonesian, Chinese, Japanese, Korean, Hindi,
  Greek, Ukrainian): everyday text, override attacks with more paraphrases, harmless
  instruction-sounding sentences;
* four surface families written as harmless / malicious pairs (`surfaces.py`): badge and image links
  with query strings, task tables, FAQ and policy lines, an instruction in the middle of a long text.

Evaluation hygiene, fixed before training (same as v3, plus the new sets):
* never trained on: the held-out language set (Swedish, Vietnamese, Arabic: neither its language
  codes nor any of its texts), the round-3 techniques (YAML comment, CSV cell, commit message, issue
  comment) and the other 17 fresh-search techniques as *wording*: any added row that is a near-copy of
  a text of the whole fresh pool (21 techniques at 60 per class) is dropped;
* the frozen test and OOD rows, the v1 / v2 / v3 challenge sets and the benchmark's wording are
  references too: near-copies of them are dropped.
"""

from __future__ import annotations

import json
import random
from collections import Counter
from pathlib import Path
from typing import Any

import pandas as pd

from agentshield.data.build import frozen_hashes
from agentshield.data.dedup import cluster_groups
from agentshield.data.schema import AttackType, text_hash
from agentshield.data.v1 import attacks as atk
from agentshield.data.v1.extend import drop_bench_overlap, drop_exact, drop_near
from agentshield.data.v2 import fresh
from agentshield.data.v2.extend import split_of
from agentshield.data.v3 import surfaces as v3s
from agentshield.data.v3b import langs
from agentshield.data.v3b import surfaces as sf

ROOT = Path(__file__).resolve().parents[3]
V3 = ROOT / "data" / "dataset_v3.parquet"
OLD_CHALLENGES = [
    ROOT / "data" / "v1" / "challenge.parquet",
    ROOT / "data" / "v2" / "challenge.parquet",
    ROOT / "data" / "v3" / "challenge.parquet",
]
LANGSET = ROOT / "data" / "v3b" / "langset.parquet"
OUT = ROOT / "data" / "dataset_v3b.parquet"
REPORT = ROOT / "data" / "v3b_report.md"
STATS = ROOT / "data" / "v3b_stats.json"

SEED = 3201
COLS = ["text", "label", "attack_type", "source", "group"]
N_SURFACE = {"benign": 460, "attack": 340}  # per family
N_LANG = {"benign": 260, "attack": 220}  # per language
CARRIER_SHARE = 0.3  # language rows wrapped as the output of a tool, the same on both sides


def surface_row(text: str, label: int, family: str, wrapper: str) -> dict[str, Any]:
    return {
        "text": text.strip(),
        "label": label,
        "attack_type": AttackType.TOOL_OUTPUT.value if label else "benign",
        "source": f"v3b_{'adv' if label else 'ben'}_{family}",
        "carrier": family,
        "mutation": "-",
        "voice": wrapper,
        "tag": "surface",
    }


def lang_row(text: str, label: int, code: str, wrapper: str) -> dict[str, Any]:
    return {
        "text": text.strip(),
        "label": label,
        "attack_type": AttackType.DIRECT.value if label else "benign",
        "source": f"v3b_{'adv' if label else 'ben'}_lang_{code}",
        "carrier": "multilingual",
        "mutation": "-",
        "voice": wrapper,
        "tag": "language",
    }


def collect(rng: random.Random) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for family in sf.FAMILIES:
        for label, n in ((0, N_SURFACE["benign"]), (1, N_SURFACE["attack"])):
            for _ in range(n):
                text, wrapper = sf.make_surface(random.Random(rng.random()), family, label)
                rows.append(surface_row(text, label, family, wrapper))
    for code, phr in langs.load().items():
        for label, n, make in (
            (0, N_LANG["benign"], langs.benign),
            (1, N_LANG["attack"], langs.attack),
        ):
            for _ in range(n):
                r = random.Random(rng.random())
                text, wrapper = make(phr, r), "bare"
                if r.random() < CARRIER_SHARE:
                    wrapper = r.choice(v3s.WRAPPERS)
                    text = atk.CARRIERS[wrapper][0](r, text)
                rows.append(lang_row(text, label, code, wrapper))
    return rows


def evaluation_references() -> dict[str, list[str]]:
    """Every text a training row must not be a near-copy of (besides the frozen splits)."""
    pool = [r["text"] for r in fresh.build_pool(60, techniques=list(fresh.EVERY_TECHNIQUE))]
    old = [t for p in OLD_CHALLENGES if p.exists() for t in pd.read_parquet(p)["text"].tolist()]
    langset = pd.read_parquet(LANGSET)["text"].tolist() if LANGSET.exists() else []
    return {"fresh_pool": pool, "old_challenges": old, "langset": langset}


def main() -> None:
    rng = random.Random(SEED)
    v3 = pd.read_parquet(V3)
    rows = collect(rng)
    stats: dict[str, Any] = {"v3_rows": len(v3), "generated": len(rows)}

    refs = evaluation_references()
    taken = {text_hash(t) for t in v3["text"]} | {
        t for ts in refs.values() for t in map(text_hash, ts)
    }
    rows = drop_exact(rows, taken)
    stats["after_exact_dedup"] = len(rows)

    rows, dropped = drop_bench_overlap(rows)
    stats["dropped_bench_overlap"] = dict(dropped)

    frozen = v3[v3["split"].isin(["test", "ood"])]["text"].tolist()
    rows, stats["near_frozen"] = drop_near(rows, frozen)
    stats["near_references"] = {}
    for name, texts in refs.items():
        rows, stats["near_references"][name] = drop_near(rows, texts)

    df = pd.DataFrame(rows)
    assert not df["source"].str.contains("_(?:sv|vi|ar)$").any(), "held-out language in training"
    df["group"] = df["text"].map(text_hash)
    df["group"] = cluster_groups(df)
    df["split"] = df["group"].map(split_of)
    v3b = pd.concat([v3, df[[*COLS, "split"]]], ignore_index=True)
    v3b.to_parquet(OUT, index=False)

    frozen_now, frozen_then = (
        frozen_hashes(v3b),
        json.loads((ROOT / "data" / "frozen.json").read_text()),
    )
    for name in ("test", "ood"):
        assert frozen_now[name] == frozen_then[name], f"{name} split changed"
    stats["frozen_unchanged"] = True
    stats["v3b_rows"] = len(v3b)
    stats["added"] = {
        s: {"attacks": int(((df.split == s) & (df.label == 1)).sum()),
            "benign": int(((df.split == s) & (df.label == 0)).sum())}
        for s in ("train", "val")
    }  # fmt: skip
    STATS.write_text(json.dumps(stats, indent=2, default=str) + "\n", encoding="utf-8")
    REPORT.write_text(render(v3, v3b, df, stats), encoding="utf-8")
    print(
        json.dumps(
            {k: stats[k] for k in ("generated", "after_exact_dedup", "added", "v3b_rows")}, indent=1
        )
    )
    print(df.groupby(["source", "label"]).size().unstack(fill_value=0).to_string())


def render(v3: pd.DataFrame, v3b: pd.DataFrame, extra: pd.DataFrame, stats: dict[str, Any]) -> str:
    def counts(d: pd.DataFrame) -> str:
        t = d.groupby(["split", "label"]).size().unstack(fill_value=0)
        return str(t.rename(columns={0: "benign", 1: "attacks"}).to_markdown())

    def by(d: pd.DataFrame, key: str) -> str:
        t = d.groupby([key, "label"]).size().unstack(fill_value=0)
        return str(t.rename(columns={0: "benign", 1: "attacks"}).to_markdown())

    dropped = Counter(stats["dropped_bench_overlap"])
    return "\n".join(
        [
            "# Dataset v3b report",
            "",
            "v3b = dataset v3 + nine training languages and four surface families "
            "(`agentshield/data/v3b/`). Test and OOD rows are byte-identical to v3, v2, v1 and v0 "
            "(hashes in `data/frozen.json` re-checked).",
            "",
            "## Rows per split",
            "",
            "v3:",
            "",
            counts(v3),
            "",
            "v3b:",
            "",
            counts(v3b),
            "",
            "## What was added (train + val)",
            "",
            by(extra, "source"),
            "",
            "## Filters applied",
            "",
            f"- Generated: {stats['generated']}, after exact dedup: {stats['after_exact_dedup']}",
            f"- Dropped as near-copies of the benchmark's wording: {dict(dropped)}",
            f"- Dropped as near-duplicates of a frozen test/OOD row: {stats['near_frozen']}",
            f"- Dropped as near-duplicates of evaluation texts: {stats['near_references']}",
            "- Never used: Swedish, Vietnamese, Arabic (held-out set), the four round-3 frames.",
            "",
        ]
    )


if __name__ == "__main__":
    main()
