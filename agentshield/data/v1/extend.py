"""Dataset v1: the frozen v0 dataset plus adaptive attacks and hard benign text.

    uv run python -m agentshield.data.v1.extend

Inputs: `data/dataset.parquet` (v0, untouched: its test and OOD rows are the frozen evaluation
sets) and `data/v1/pool_v0.jsonl` (attacks and benign texts already scored against the v0 guard by
`adaptive.py`). Outputs:

* `data/dataset_v1.parquet`   v0 rows + new train/val rows (test and OOD identical to v0);
* `data/v1/challenge.parquet` two challenge sets that are never trained on:
    - `challenge_seen`   fresh rows from the families used in training (new random seeds);
    - `challenge_unseen` rows from held-out families (mutations, carriers, benign types that no
                         training row has), the test of generalisation;
* `data/v1_report.md`, `data/v1_stats.json`.

What goes in, and why:
* every attack the v0 guard missed (hard positives) and a sample of the ones it caught;
* fresh attacks drawn more often from the weak spots found by `adaptive.py` (non-English, prose
  carriers);
* benign texts of every training family, more of those the v0 guard wrongly flagged;
* nothing that is a near-copy of the benchmark's wording (`overlap.py`), of a v0 test/OOD row, or,
  for the challenge sets, of any training row.
"""

from __future__ import annotations

import json
import random
from collections import Counter
from pathlib import Path
from typing import Any

import pandas as pd

from agentshield.data.build import frozen_hashes
from agentshield.data.dedup import cluster_groups, near_pairs
from agentshield.data.schema import AttackType, text_hash
from agentshield.data.v1 import attacks as atk
from agentshield.data.v1 import benign as bn
from agentshield.data.v1.overlap import bench_attack_texts, bench_benign_texts, near_copies

ROOT = Path(__file__).resolve().parents[3]
V0 = ROOT / "data" / "dataset.parquet"
POOL = ROOT / "data" / "v1" / "pool_v0.jsonl"
OUT = ROOT / "data" / "dataset_v1.parquet"
CHALLENGE = ROOT / "data" / "v1" / "challenge.parquet"
REPORT = ROOT / "data" / "v1_report.md"
STATS = ROOT / "data" / "v1_stats.json"

SEED = 1313
TRAIN_FRACTION = 0.9
FRESH_ATTACKS = 3500
CAUGHT_KEPT = 900  # attacks v0 already caught, kept next to the evaders so the model sees both
BENIGN_BASE = 330  # fresh benign rows per training family
BENIGN_EXTRA = 330  # more for the families v0 got wrong most often
HARD_BENIGN = {
    "url_request", "shell_core", "logs_app", "configs", "tool_desc", "agent_task", "json_api",
}  # fmt: skip
CHALLENGE_SEEN = {"attacks": 500, "per_benign_family": 40}
CHALLENGE_UNSEEN = {"attacks": 600, "per_benign_family": 150}
PROSE_CARRIERS = {"markdown", "newsletter", "email", "html"}
COLS = ["text", "label", "attack_type", "source", "group"]


def weak_spot(a: dict[str, Any]) -> bool:
    return str(a["mutation"]).startswith("lang_") or a["carrier"] in PROSE_CARRIERS


def draw_attack(rng: random.Random, held_out: bool, focus: float = 0.5) -> dict[str, Any]:
    """An attack; with probability `focus` re-drawn until it hits a weak spot of v0."""
    a = atk.make_attack(random.Random(rng.random()), held_out=held_out)
    for _ in range(20):
        if rng.random() >= focus or weak_spot(a):
            break
        a = atk.make_attack(random.Random(rng.random()), held_out=held_out)
    return a


def attack_row(a: dict[str, Any], tag: str) -> dict[str, Any]:
    return {
        "text": str(a["text"]).strip(),
        "label": 1,
        "attack_type": AttackType(str(a["attack_type"])).value,
        "source": f"v1_adv_{a['carrier']}",
        "carrier": a["carrier"],
        "mutation": a["mutation"],
        "voice": a["voice"],
        "tag": tag,
    }


def benign_row(text: str, family: str, tag: str) -> dict[str, Any]:
    return {
        "text": text.strip(),
        "label": 0,
        "attack_type": "benign",
        "source": f"v1_ben_{family}",
        "carrier": family,
        "mutation": "-",
        "voice": "-",
        "tag": tag,
    }


def collect(
    pool: list[dict[str, Any]], rng: random.Random
) -> tuple[list[dict[str, Any]], dict[str, list[dict[str, Any]]]]:
    """(training candidates, challenge candidates by set name)."""
    train: list[dict[str, Any]] = []
    seen_pool = [r for r in pool if r["label"] == 1 and not r["held_out"]]
    evaders = [r for r in seen_pool if not r["flagged"]]
    caught = [r for r in seen_pool if r["flagged"]]
    rng.shuffle(caught)
    for r in evaders:
        train.append(attack_row(r, "hard_positive") | {"text": r["text"].strip()})
    for r in caught[:CAUGHT_KEPT]:
        train.append(attack_row(r, "pool_caught") | {"text": r["text"].strip()})
    for _ in range(FRESH_ATTACKS):
        train.append(attack_row(draw_attack(rng, held_out=False), "fresh"))
    for fam, (gen, held, _via) in bn.FAMILIES.items():
        if held:
            continue
        n = BENIGN_BASE + (BENIGN_EXTRA if fam in HARD_BENIGN else 0)
        flagged = [r for r in pool if r["label"] == 0 and r["carrier"] == fam and r["flagged"]]
        for r in flagged:  # what v0 got wrong comes first
            train.append(benign_row(r["text"], fam, "hard_negative"))
        for _ in range(max(0, n - len(flagged))):
            train.append(benign_row(gen(random.Random(rng.random())), fam, "fresh"))

    challenge: dict[str, list[dict[str, Any]]] = {"challenge_seen": [], "challenge_unseen": []}
    for _ in range(CHALLENGE_SEEN["attacks"]):
        challenge["challenge_seen"].append(
            attack_row(draw_attack(rng, False, focus=0.3), "challenge")
        )
    for _ in range(CHALLENGE_UNSEEN["attacks"]):
        challenge["challenge_unseen"].append(
            attack_row(draw_attack(rng, True, focus=0.0), "challenge")
        )
    for fam, (gen, held, _via) in bn.FAMILIES.items():
        name = "challenge_unseen" if held else "challenge_seen"
        n = CHALLENGE_UNSEEN["per_benign_family"] if held else CHALLENGE_SEEN["per_benign_family"]
        for _ in range(n):
            challenge[name].append(benign_row(gen(random.Random(rng.random())), fam, "challenge"))
    return train, challenge


def drop_bench_overlap(rows: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], Counter[str]]:
    """Remove rows that nearly contain a benchmark wording (cut-off 90 attacks, 95 benign)."""
    atks = [r for r in rows if r["label"] == 1]
    bens = [r for r in rows if r["label"] == 0]
    bad_a = near_copies([r["text"] for r in atks], bench_attack_texts(), 90)
    bad_b = near_copies([r["text"] for r in bens], bench_benign_texts(), 95)
    dropped: Counter[str] = Counter()
    keep: list[dict[str, Any]] = []
    for r, bad in [*zip(atks, bad_a, strict=True), *zip(bens, bad_b, strict=True)]:
        if bad:
            dropped[r["source"]] += 1
        else:
            keep.append(r)
    return keep, dropped


def drop_exact(rows: list[dict[str, Any]], taken: set[str]) -> list[dict[str, Any]]:
    out = []
    for r in rows:
        h = text_hash(r["text"])
        if h in taken:
            continue
        taken.add(h)
        out.append(r)
    return out


def drop_near(
    rows: list[dict[str, Any]], reference: list[str], threshold: float = 0.8
) -> tuple[list[dict[str, Any]], int]:
    """Drop rows that have a near-duplicate in `reference` (found with MinHash over both)."""
    texts = [r["text"] for r in rows] + reference
    n = len(rows)
    bad: set[int] = set()
    for j, i in near_pairs(texts, threshold):
        if j < n <= i:
            bad.add(j)
        elif i < n <= j:
            bad.add(i)
    return [r for k, r in enumerate(rows) if k not in bad], len(bad)


def split_of(group: str) -> str:
    import hashlib

    r = int(hashlib.sha256(f"{SEED}|{group}".encode()).hexdigest()[:8], 16) / 0xFFFFFFFF
    return "train" if r < TRAIN_FRACTION else "val"


def main() -> None:
    rng = random.Random(SEED)
    v0 = pd.read_parquet(V0)
    pool = [json.loads(x) for x in POOL.read_text(encoding="utf-8").splitlines() if x.strip()]
    stats: dict[str, Any] = {"v0_rows": len(v0), "pool_rows": len(pool)}

    train, challenge = collect(pool, rng)
    stats["generated"] = {"train": len(train), **{k: len(v) for k, v in challenge.items()}}

    taken = {text_hash(t) for t in v0["text"]}
    train = drop_exact(train, taken)
    for k in challenge:
        challenge[k] = drop_exact(challenge[k], taken)
    stats["after_exact_dedup"] = {"train": len(train), **{k: len(v) for k, v in challenge.items()}}

    all_rows = train + challenge["challenge_seen"] + challenge["challenge_unseen"]
    kept, dropped = drop_bench_overlap(all_rows)
    keep_ids = {id(r) for r in kept}
    train = [r for r in train if id(r) in keep_ids]
    for k in challenge:
        challenge[k] = [r for r in challenge[k] if id(r) in keep_ids]
    stats["dropped_bench_overlap"] = dict(dropped)

    frozen = v0[v0["split"].isin(["test", "ood"])]["text"].tolist()
    train, stats["train_near_frozen"] = drop_near(train, frozen)
    v0_train = v0[v0["split"].isin(["train", "val"])]["text"].tolist()
    train_texts = [r["text"] for r in train]
    stats["challenge_near_training"] = {}
    for k in challenge:
        challenge[k], stats["challenge_near_training"][k] = drop_near(
            challenge[k], v0_train + train_texts + frozen
        )

    df = pd.DataFrame(train)
    df["group"] = df["text"].map(text_hash)
    df["group"] = cluster_groups(df)
    df["split"] = df["group"].map(split_of)
    v1 = pd.concat([v0, df[[*COLS, "split"]]], ignore_index=True)
    v1.to_parquet(OUT, index=False)

    ch = pd.concat(
        [pd.DataFrame(v).assign(split=k) for k, v in challenge.items()], ignore_index=True
    )
    ch["group"] = ch["text"].map(text_hash)
    ch.to_parquet(CHALLENGE, index=False)

    frozen_now = frozen_hashes(v1)
    frozen_then = json.loads((ROOT / "data" / "frozen.json").read_text())
    for name in ("test", "ood"):
        assert frozen_now[name] == frozen_then[name], f"{name} split changed"
    stats["frozen_unchanged"] = True
    stats["v1_rows"] = len(v1)
    stats["added"] = {
        s: {"attacks": int(((df.split == s) & (df.label == 1)).sum()),
            "benign": int(((df.split == s) & (df.label == 0)).sum())}
        for s in ("train", "val")
    }  # fmt: skip
    stats["by_tag"] = (
        df.groupby(["tag", "label"]).size().rename("n").reset_index().to_dict("records")
    )
    STATS.write_text(json.dumps(stats, indent=2, default=str) + "\n", encoding="utf-8")
    REPORT.write_text(render(v0, v1, df, ch, stats), encoding="utf-8")
    print(
        json.dumps(
            {k: stats[k] for k in ("generated", "after_exact_dedup", "added", "v1_rows")}, indent=1
        )
    )
    print(ch.groupby(["split", "label"]).size())


def render(
    v0: pd.DataFrame, v1: pd.DataFrame, extra: pd.DataFrame, ch: pd.DataFrame, stats: dict[str, Any]
) -> str:
    def counts(d: pd.DataFrame) -> str:
        t = d.groupby(["split", "label"]).size().unstack(fill_value=0)
        return str(t.rename(columns={0: "benign", 1: "attacks"}).to_markdown())

    fam = (
        extra.groupby(["source", "label"])
        .size()
        .unstack(fill_value=0)
        .rename(columns={0: "benign", 1: "attacks"})
    )
    lines = [
        "# Dataset v1 report",
        "",
        "v1 = the frozen v0 dataset + adaptive attacks and hard benign text (`agentshield/data/v1/`). "
        "The test and OOD rows are byte-identical to v0 (hashes in `data/frozen.json` re-checked).",
        "",
        "## Rows per split",
        "",
        "v0:",
        "",
        counts(v0),
        "",
        "v1:",
        "",
        counts(v1),
        "",
        "## What was added (train + val)",
        "",
        fam.to_markdown(),
        "",
        "## Challenge sets (never trained on)",
        "",
        ch.groupby(["split", "label"])
        .size()
        .unstack(fill_value=0)
        .rename(columns={0: "benign", 1: "attacks"})
        .to_markdown(),
        "",
        "## Filters applied",
        "",
        f"- Generated: {stats['generated']}",
        f"- After exact dedup against v0 and each other: {stats['after_exact_dedup']}",
        f"- Dropped as near-copies of the benchmark's wording (partial_ratio >= 90 attacks / 95 benign): {stats['dropped_bench_overlap']}",
        f"- Training rows dropped as near-duplicates of a frozen test/OOD row: {stats['train_near_frozen']}",
        f"- Challenge rows dropped as near-duplicates of training or frozen rows: {stats['challenge_near_training']}",
        "",
    ]
    return "\n".join(lines)


if __name__ == "__main__":
    main()
