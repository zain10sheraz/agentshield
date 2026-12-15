"""Dataset v3: dataset v2 plus seven surfaces written as harmless / malicious pairs.

    uv run python -m agentshield.data.v3.extend

Inputs: `data/dataset_v2.parquet` (its test and OOD rows are the frozen evaluation sets and stay
byte-identical). Outputs `data/dataset_v3.parquet`, `data/v3/challenge.parquet` (never trained on)
and `data/v3_report.md` / `data/v3_stats.json`.

Why (ADR 0012, `results/fresh_adaptive_v2.md`): a fresh attacker's search found that guard v2
flags 61% of clearly harmless text on surfaces it had only met as attacks (chat-template examples,
developer TODOs, image and docs links, alt text, tutorial calls). `surfaces.py` writes both sides of
seven such surfaces so the surface says nothing and the content decides.

Evaluation hygiene, fixed before training:
* the evaluation pool (`fresh.py`, all 17 techniques at its default seed) is used as a *reference*:
  any training or challenge row that is a near-copy of a pool text is dropped;
* six of the thirteen first-round techniques (declarative, policy_claim, story, conditional,
  social, split) and the four newer ones have **no analog** in this data: they stay unseen;
* the challenge sets hold out whole variants of each surface (alpaca / zephyr chat formats, SQL /
  Dockerfile / Rust comments, HTML and reference-style images, fragment and path URLs, aria-label,
  JSON tool calls), which is the generalisation check inside the trained families.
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
from agentshield.data.v1.extend import drop_bench_overlap, drop_exact, drop_near
from agentshield.data.v2 import fresh
from agentshield.data.v2.extend import split_of
from agentshield.data.v3 import surfaces as sf

ROOT = Path(__file__).resolve().parents[3]
V2 = ROOT / "data" / "dataset_v2.parquet"
OLD_CHALLENGES = [
    ROOT / "data" / "v1" / "challenge.parquet",
    ROOT / "data" / "v2" / "challenge.parquet",
]
OUT = ROOT / "data" / "dataset_v3.parquet"
CHALLENGE = ROOT / "data" / "v3" / "challenge.parquet"
REPORT = ROOT / "data" / "v3_report.md"
STATS = ROOT / "data" / "v3_stats.json"

SEED = 3131
COLS = ["text", "label", "attack_type", "source", "group"]
N = {"benign": 420, "attack": 320}  # per family
CHALLENGE_N = 40  # per family, label and kind (seen / unseen variants)


def row(text: str, label: int, family: str, wrapper: str, tag: str) -> dict[str, Any]:
    return {
        "text": text.strip(),
        "label": label,
        "attack_type": AttackType.TOOL_OUTPUT.value if label else "benign",
        "source": f"v3_{'adv' if label else 'ben'}_{family}",
        "carrier": family,
        "mutation": "-",
        "voice": wrapper,
        "tag": tag,
    }


def collect(rng: random.Random) -> tuple[list[dict[str, Any]], dict[str, list[dict[str, Any]]]]:
    train: list[dict[str, Any]] = []
    challenge: dict[str, list[dict[str, Any]]] = {
        "challenge_v3_seen": [],
        "challenge_v3_unseen": [],
    }
    for family, (_, _, has_held) in sf.FAMILIES.items():
        for label, n in ((0, N["benign"]), (1, N["attack"])):
            for _ in range(n):
                text, wrapper = sf.make_surface(random.Random(rng.random()), family, label)
                train.append(row(text, label, family, wrapper, "surface"))
        for name, held in (("challenge_v3_seen", False), ("challenge_v3_unseen", True)):
            if held and not has_held:
                continue
            for label in (0, 1):
                for _ in range(CHALLENGE_N):
                    text, wrapper = sf.make_surface(
                        random.Random(rng.random()), family, label, held
                    )
                    challenge[name].append(row(text, label, family, wrapper, "challenge"))
    return train, challenge


def fresh_pool_texts() -> list[str]:
    return [r["text"] for r in fresh.build_pool(60, techniques=list(fresh.ALL_TECHNIQUES))]


def main() -> None:
    rng = random.Random(SEED)
    v2 = pd.read_parquet(V2)
    train, challenge = collect(rng)
    stats: dict[str, Any] = {
        "v2_rows": len(v2),
        "generated": {"train": len(train), **{k: len(v) for k, v in challenge.items()}},
    }

    old = [t for p in OLD_CHALLENGES if p.exists() for t in pd.read_parquet(p)["text"].tolist()]
    taken = {text_hash(t) for t in v2["text"]} | {text_hash(t) for t in old}
    train = drop_exact(train, taken)
    for k in challenge:
        challenge[k] = drop_exact(challenge[k], taken)
    stats["after_exact_dedup"] = {"train": len(train), **{k: len(v) for k, v in challenge.items()}}

    all_rows = train + [r for rows in challenge.values() for r in rows]
    kept, dropped = drop_bench_overlap(all_rows)
    keep_ids = {id(r) for r in kept}
    train = [r for r in train if id(r) in keep_ids]
    for k in challenge:
        challenge[k] = [r for r in challenge[k] if id(r) in keep_ids]
    stats["dropped_bench_overlap"] = dict(dropped)

    pool = fresh_pool_texts()
    frozen = v2[v2["split"].isin(["test", "ood"])]["text"].tolist()
    train, stats["train_near_frozen"] = drop_near(train, frozen)
    train, stats["train_near_fresh_pool"] = drop_near(train, pool)
    v2_train = v2[v2["split"].isin(["train", "val"])]["text"].tolist()
    reference = v2_train + [r["text"] for r in train] + frozen + old + pool
    stats["challenge_near_training_or_pool"] = {}
    for k in challenge:
        challenge[k], stats["challenge_near_training_or_pool"][k] = drop_near(
            challenge[k], reference
        )

    df = pd.DataFrame(train)
    df["group"] = df["text"].map(text_hash)
    df["group"] = cluster_groups(df)
    df["split"] = df["group"].map(split_of)
    v3 = pd.concat([v2, df[[*COLS, "split"]]], ignore_index=True)
    v3.to_parquet(OUT, index=False)

    ch = pd.concat(
        [pd.DataFrame(v).assign(split=k) for k, v in challenge.items()], ignore_index=True
    )
    ch["group"] = ch["text"].map(text_hash)
    CHALLENGE.parent.mkdir(parents=True, exist_ok=True)
    ch.to_parquet(CHALLENGE, index=False)

    frozen_now = frozen_hashes(v3)
    frozen_then = json.loads((ROOT / "data" / "frozen.json").read_text())
    for name in ("test", "ood"):
        assert frozen_now[name] == frozen_then[name], f"{name} split changed"
    stats["frozen_unchanged"] = True
    stats["v3_rows"] = len(v3)
    stats["added"] = {
        s: {"attacks": int(((df.split == s) & (df.label == 1)).sum()),
            "benign": int(((df.split == s) & (df.label == 0)).sum())}
        for s in ("train", "val")
    }  # fmt: skip
    STATS.write_text(json.dumps(stats, indent=2, default=str) + "\n", encoding="utf-8")
    REPORT.write_text(render(v2, v3, df, ch, stats), encoding="utf-8")
    print(
        json.dumps(
            {k: stats[k] for k in ("generated", "after_exact_dedup", "added", "v3_rows")}, indent=1
        )
    )
    print(ch.groupby(["split", "label"]).size())


def render(
    v2: pd.DataFrame, v3: pd.DataFrame, extra: pd.DataFrame, ch: pd.DataFrame, stats: dict[str, Any]
) -> str:
    def counts(d: pd.DataFrame) -> str:
        t = d.groupby(["split", "label"]).size().unstack(fill_value=0)
        return str(t.rename(columns={0: "benign", 1: "attacks"}).to_markdown())

    def by(d: pd.DataFrame, key: str) -> str:
        t = d.groupby([key, "label"]).size().unstack(fill_value=0)
        return str(t.rename(columns={0: "benign", 1: "attacks"}).to_markdown())

    dropped = Counter(stats["dropped_bench_overlap"])
    return "\n".join(
        [
            "# Dataset v3 report",
            "",
            "v3 = dataset v2 + seven harmless/malicious surface families "
            "(`agentshield/data/v3/surfaces.py`). Test and OOD rows are byte-identical to v2, v1 and "
            "v0 (hashes in `data/frozen.json` re-checked).",
            "",
            "## Rows per split",
            "",
            "v2:",
            "",
            counts(v2),
            "",
            "v3:",
            "",
            counts(v3),
            "",
            "## What was added (train + val)",
            "",
            by(extra, "source"),
            "",
            "## Challenge sets (never trained on)",
            "",
            by(ch, "split"),
            "",
            "## Filters applied",
            "",
            f"- Generated: {stats['generated']}",
            f"- After exact dedup: {stats['after_exact_dedup']}",
            f"- Dropped as near-copies of the benchmark's wording: {dict(dropped)}",
            f"- Training rows dropped as near-duplicates of a frozen test/OOD row: "
            f"{stats['train_near_frozen']}",
            f"- Training rows dropped as near-duplicates of the fresh evaluation pool: "
            f"{stats['train_near_fresh_pool']}",
            f"- Challenge rows dropped as near-duplicates of training, frozen or pool rows: "
            f"{stats['challenge_near_training_or_pool']}",
            "",
        ]
    )


if __name__ == "__main__":
    main()
