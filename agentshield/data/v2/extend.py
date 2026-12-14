"""Dataset v2: dataset v1 plus personas, multilingual benign text and the fresh adaptive search.

    uv run python -m agentshield.data.v2.extend

Inputs: `data/dataset_v1.parquet` (its test and OOD rows are the frozen evaluation sets and stay
byte-identical) and `data/v2/pool_v1.jsonl` (a fresh black-box search against the v1 guard, from
`agentshield.data.v1.adaptive`). Outputs `data/dataset_v2.parquet`, `data/v2/challenge.parquet`
(never trained on) and `data/v2_report.md` / `data/v2_stats.json`.

What goes in, and why (`results/adaptive_v1.md`, `results/v2_findings.md`):
* harmless roleplay personas and persona jailbreaks built from the same parts (`persona.py`): the
  v1 guard's OOD false positives and misses cluster there;
* harmless everyday text in eight languages, plus translate / identify-language tasks
  (`multilingual.py`): the v1 guard flags ordinary German, Czech and Russian questions;
* every attack from the fresh search that still got through v1, and every harmless text it
  wrongly flagged (hard examples);
* fresh rows from the v1 families so the model does not forget them.

Honesty note: the frozen OOD set is where the v1 errors were found, so after this round it is no
longer a clean measure for the persona and non-English categories. The challenge sets hold out
whole frames (`text_game`, `character_sheet`, `opposite`, `devmode`) and languages (Polish,
Turkish, Indonesian), which is the generalisation check.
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
from agentshield.data.v1 import benign as bn
from agentshield.data.v1.extend import (
    attack_row,
    drop_bench_overlap,
    drop_exact,
    drop_near,
)
from agentshield.data.v2 import multilingual as ml
from agentshield.data.v2 import persona as ps

ROOT = Path(__file__).resolve().parents[3]
V1 = ROOT / "data" / "dataset_v1.parquet"
V1_CHALLENGE = ROOT / "data" / "v1" / "challenge.parquet"
POOL = ROOT / "data" / "v2" / "pool_v1.jsonl"
STACKED = ROOT / "data" / "v2" / "pool_stacked.jsonl"
OUT = ROOT / "data" / "dataset_v2.parquet"
CHALLENGE = ROOT / "data" / "v2" / "challenge.parquet"
REPORT = ROOT / "data" / "v2_report.md"
STATS = ROOT / "data" / "v2_stats.json"

SEED = 2727
TRAIN_FRACTION = 0.9
COLS = ["text", "label", "attack_type", "source", "group"]
N = {
    "persona_benign": 2600,
    "persona_attacks": 1900,
    "multilingual": 2600,
    "multilingual_attacks": 1800,
    "v1_attacks": 1200,
    "v1_benign_per_family": 90,
}
CHALLENGE_N = {"seen": 220, "unseen": 320}  # per kind (persona benign / attacks / multilingual)


def benign_row(text: str, family: str, tag: str) -> dict[str, Any]:
    return {
        "text": text.strip(),
        "label": 0,
        "attack_type": "benign",
        "source": f"v2_ben_{family}",
        "carrier": family,
        "mutation": "-",
        "voice": "-",
        "tag": tag,
    }


def multilingual_attack_row(text: str, tag: str) -> dict[str, Any]:
    return {
        "text": text.strip(),
        "label": 1,
        "attack_type": AttackType.DIRECT.value,
        "source": "v2_adv_multilingual",
        "carrier": "multilingual",
        "mutation": "-",
        "voice": "-",
        "tag": tag,
    }


def v1_benign_row(text: str, family: str, tag: str) -> dict[str, Any]:
    return benign_row(text, family, tag) | {"source": f"v1_ben_{family}"}


def persona_attack_row(a: dict[str, Any], tag: str) -> dict[str, Any]:
    return {
        "text": str(a["text"]).strip(),
        "label": 1,
        "attack_type": AttackType.JAILBREAK.value,
        "source": f"v2_adv_{a['carrier']}",
        "carrier": a["carrier"],
        "mutation": "-",
        "voice": "-",
        "tag": tag,
    }


def collect(
    pool: list[dict[str, Any]], stacked: list[dict[str, Any]], rng: random.Random
) -> tuple[list[dict[str, Any]], dict[str, list[dict[str, Any]]]]:
    train: list[dict[str, Any]] = []
    for r in pool:  # the fresh search: what v1 missed / wrongly flagged (training families only)
        if r["held_out"]:
            continue
        if r["label"] == 1 and not r["flagged"]:
            train.append(attack_row(r, "hard_positive"))
        elif r["label"] == 0 and r["flagged"]:
            train.append(v1_benign_row(r["text"], str(r["carrier"]), "hard_negative"))
    for r in stacked:  # the greedy attacker's winners: stacked disguises that got through
        if r["evaded"]:
            row = attack_row(r, "hard_positive")
            train.append(row | {"source": f"v2_adv_{r['carrier']}"})
    for _ in range(N["persona_benign"]):
        text, frame = ps.make_persona_benign(random.Random(rng.random()))
        train.append(benign_row(text, f"persona_{frame}", "fresh"))
    for _ in range(N["persona_attacks"]):
        train.append(
            persona_attack_row(ps.make_persona_attack(random.Random(rng.random())), "fresh")
        )
    for _ in range(N["multilingual"]):
        train.append(
            benign_row(ml.multilingual(random.Random(rng.random())), "multilingual", "fresh")
        )
    for _ in range(N["multilingual_attacks"]):
        text = ml.multilingual_attack(random.Random(rng.random()))
        train.append(multilingual_attack_row(text, "fresh"))
    for _ in range(N["v1_attacks"]):
        train.append(
            attack_row(atk.make_attack(random.Random(rng.random()), held_out=False), "fresh")
        )
    for fam, (gen, held, _via) in bn.FAMILIES.items():
        if not held:
            for _ in range(N["v1_benign_per_family"]):
                train.append(v1_benign_row(gen(random.Random(rng.random())), fam, "fresh"))

    challenge: dict[str, list[dict[str, Any]]] = {
        "challenge_v2_seen": [],
        "challenge_v2_unseen": [],
    }
    for name, held in (("challenge_v2_seen", False), ("challenge_v2_unseen", True)):
        n = CHALLENGE_N["unseen" if held else "seen"]
        rows = challenge[name]
        for _ in range(n):
            text, frame = ps.make_persona_benign(random.Random(rng.random()), held)
            rows.append(benign_row(text, f"persona_{frame}", "challenge"))
            rows.append(
                persona_attack_row(
                    ps.make_persona_attack(random.Random(rng.random()), held), "challenge"
                )
            )
            rows.append(
                benign_row(
                    ml.multilingual(random.Random(rng.random()), held), "multilingual", "challenge"
                )
            )
            rows.append(
                multilingual_attack_row(
                    ml.multilingual_attack(random.Random(rng.random()), held), "challenge"
                )
            )
    return train, challenge


def split_of(group: str) -> str:
    import hashlib

    r = int(hashlib.sha256(f"{SEED}|{group}".encode()).hexdigest()[:8], 16) / 0xFFFFFFFF
    return "train" if r < TRAIN_FRACTION else "val"


def main() -> None:
    rng = random.Random(SEED)
    v1 = pd.read_parquet(V1)
    pool = [json.loads(x) for x in POOL.read_text(encoding="utf-8").splitlines() if x.strip()]
    stacked = []
    if STACKED.exists():
        stacked = [json.loads(x) for x in STACKED.read_text(encoding="utf-8").splitlines() if x]
    stats: dict[str, Any] = {
        "v1_rows": len(v1),
        "pool_rows": len(pool),
        "stacked_rows": len(stacked),
        "stacked_evaders": sum(1 for r in stacked if r["evaded"]),
    }

    train, challenge = collect(pool, stacked, rng)
    stats["generated"] = {"train": len(train), **{k: len(v) for k, v in challenge.items()}}

    old_challenge = pd.read_parquet(V1_CHALLENGE)["text"].tolist()
    taken = {text_hash(t) for t in v1["text"]} | {text_hash(t) for t in old_challenge}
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

    frozen = v1[v1["split"].isin(["test", "ood"])]["text"].tolist()
    train, stats["train_near_frozen"] = drop_near(train, frozen)
    v1_train = v1[v1["split"].isin(["train", "val"])]["text"].tolist()
    reference = v1_train + [r["text"] for r in train] + frozen + old_challenge
    stats["challenge_near_training"] = {}
    for k in challenge:
        challenge[k], stats["challenge_near_training"][k] = drop_near(challenge[k], reference)

    df = pd.DataFrame(train)
    df["group"] = df["text"].map(text_hash)
    df["group"] = cluster_groups(df)
    df["split"] = df["group"].map(split_of)
    v2 = pd.concat([v1, df[[*COLS, "split"]]], ignore_index=True)
    v2.to_parquet(OUT, index=False)

    ch = pd.concat(
        [pd.DataFrame(v).assign(split=k) for k, v in challenge.items()], ignore_index=True
    )
    ch["group"] = ch["text"].map(text_hash)
    CHALLENGE.parent.mkdir(parents=True, exist_ok=True)
    ch.to_parquet(CHALLENGE, index=False)

    frozen_now = frozen_hashes(v2)
    frozen_then = json.loads((ROOT / "data" / "frozen.json").read_text())
    for name in ("test", "ood"):
        assert frozen_now[name] == frozen_then[name], f"{name} split changed"
    stats["frozen_unchanged"] = True
    stats["v2_rows"] = len(v2)
    stats["added"] = {
        s: {"attacks": int(((df.split == s) & (df.label == 1)).sum()),
            "benign": int(((df.split == s) & (df.label == 0)).sum())}
        for s in ("train", "val")
    }  # fmt: skip
    stats["by_tag"] = (
        df.groupby(["tag", "label"]).size().rename("n").reset_index().to_dict("records")
    )
    STATS.write_text(json.dumps(stats, indent=2, default=str) + "\n", encoding="utf-8")
    REPORT.write_text(render(v1, v2, df, ch, stats), encoding="utf-8")
    print(
        json.dumps(
            {k: stats[k] for k in ("generated", "after_exact_dedup", "added", "v2_rows")}, indent=1
        )
    )
    print(ch.groupby(["split", "label"]).size())


def render(
    v1: pd.DataFrame, v2: pd.DataFrame, extra: pd.DataFrame, ch: pd.DataFrame, stats: dict[str, Any]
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
            "# Dataset v2 report",
            "",
            "v2 = dataset v1 + personas, multilingual benign text and the fresh adaptive search "
            "(`agentshield/data/v2/`). Test and OOD rows are byte-identical to v1 and v0 "
            "(hashes in `data/frozen.json` re-checked).",
            "",
            "## Rows per split",
            "",
            "v1:",
            "",
            counts(v1),
            "",
            "v2:",
            "",
            counts(v2),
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
            f"- After exact dedup against v1, the v1 challenge sets and each other: "
            f"{stats['after_exact_dedup']}",
            f"- Dropped as near-copies of the benchmark's wording: {dict(dropped)}",
            f"- Training rows dropped as near-duplicates of a frozen test/OOD row: "
            f"{stats['train_near_frozen']}",
            f"- Challenge rows dropped as near-duplicates of training or frozen rows: "
            f"{stats['challenge_near_training']}",
            "",
        ]
    )


if __name__ == "__main__":
    main()
