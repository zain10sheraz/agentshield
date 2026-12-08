"""Assemble the final dataset: public + templates + LLM-generated -> clean -> balance -> split.

Run:  uv run python -m agentshield.data.build     (or: dvc repro build)
"""

from __future__ import annotations

import hashlib
import json
import random
from pathlib import Path
from typing import Any

import pandas as pd
import yaml

from agentshield.data.dedup import cluster_groups, dedup, leakage_pairs, noisy_attack_labels
from agentshield.data.generate import batch_key, load_cache
from agentshield.data.label import load_labels
from agentshield.data.scenarios import HARD_NEGATIVE_START, SCENARIOS
from agentshield.data.schema import Example, text_hash
from agentshield.data.templates import make_benign_rows, make_rows

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "generated" / "raw.jsonl"
LABELS = ROOT / "data" / "generated" / "labels.jsonl"
HARD_SOURCES = {"tpl_benign_hard", "llm_hardneg"}
COLS = ["text", "label", "attack_type", "source", "group"]


def load_generated(path: Path, batch: int = 20, max_seeds: int = 20) -> list[Example]:
    """Rows from the batch cache. The cache is keyed by hash, so we re-derive each key."""
    cache = load_cache(path)
    out: list[Example] = []
    for seed in range(max_seeds):
        for i, (at, scenario) in enumerate(SCENARIOS):
            texts = cache.get(batch_key(at, scenario, batch, seed), [])
            src = "llm_hardneg" if i >= HARD_NEGATIVE_START else "llm_generated"
            label = int(at.value != "benign")
            out += [Example(text=t, label=label, attack_type=at, source=src) for t in texts]
    return out


def _frame(rows: list[tuple[Example, str]]) -> pd.DataFrame:
    return pd.DataFrame(
        [{**e.model_dump(mode="json"), "group": g} for e, g in rows],
    )[COLS]


def assemble(cfg: dict[str, Any]) -> pd.DataFrame:
    b = cfg["build"]
    rng = random.Random(b["seed"])
    pub = pd.read_parquet(ROOT / cfg["fetch"]["out"])
    pub["group"] = pub["text"].map(text_hash)
    carriers_df = pub[
        (pub.label == 0)
        & pub.source.isin(["squad_wikipedia", "llmail_benign", "dolly"])
        & pub.text.str.len().between(80, 1200)
    ]
    carriers = carriers_df["text"].tolist()
    tpl = make_rows(carriers, b["templates_per_type"], rng)
    tpl += make_benign_rows(carriers, b["templates_benign"], rng)
    gen = load_generated(RAW)
    parts = [pub[COLS], _frame([(e, text_hash(e.text)) for e in gen]), _frame(tpl)]
    return pd.concat(parts, ignore_index=True)


def verify_with_judge(df: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Drop rows whose second-opinion label (where one exists) disagrees with ours."""
    judged = df["text"].map(text_hash).map(load_labels(LABELS))
    # template rows have labels by construction (the judge cannot read base64 or zero-width
    # obfuscation); their judged copies only serve to measure the judge, see the report
    has = judged.notna() & ~df.source.str.startswith("tpl_")
    disagree = has & (judged != df["label"])
    per_src = {
        s: {
            "judged": int(has[df.source == s].sum()),
            "disagree": int(disagree[df.source == s].sum()),
        }
        for s in df.source.unique()
        if has[df.source == s].any()
    }
    return df[~disagree].reset_index(drop=True), {
        "per_source": per_src,
        "dropped": int(disagree.sum()),
    }


def balance(df: pd.DataFrame, hard_share: float, seed: int) -> pd.DataFrame:
    """Benign count = attack count; ~hard_share of benign are hard negatives."""
    ood = df[df["split"] == "ood"]
    rest = df[df["split"] != "ood"]
    attacks = rest[rest.label == 1]
    benign = rest[rest.label == 0]
    hard = benign[benign.source.isin(HARD_SOURCES)]
    easy = benign[~benign.source.isin(HARD_SOURCES)]
    # OOD already holds some benign rows; the in-distribution benign target matches attacks
    target = len(attacks)
    n_hard = min(len(hard), int(target * hard_share))
    n_easy = min(len(easy), target - n_hard)
    hard_s = hard.sample(n_hard, random_state=seed)
    # stratify easy benign by source so no single source dominates
    per = easy.groupby("source", group_keys=False)
    frac = n_easy / len(easy)
    easy_s = per.apply(lambda g: g.sample(frac=frac, random_state=seed), include_groups=False)
    easy_s = easy.loc[easy_s.index]
    return pd.concat([attacks, hard_s, easy_s, ood], ignore_index=True)


def assign_splits(df: pd.DataFrame, cfg: dict[str, Any]) -> pd.DataFrame:
    sp = cfg["splits"]
    df = df.copy()

    def pick(group: str) -> str:
        r = int(hashlib.sha256(f"{sp['seed']}|{group}".encode()).hexdigest()[:8], 16) / 0xFFFFFFFF
        return "train" if r < sp["train"] else "val" if r < sp["train"] + sp["val"] else "test"

    df["split"] = df["group"].map(pick)
    df.loc[df.source.isin(sp["ood_holdout_sources"]), "split"] = "ood"
    return df


def drop_ood_neighbours(df: pd.DataFrame, ood_sources: list[str]) -> tuple[pd.DataFrame, int]:
    """Remove training-side rows that are near-copies of an OOD-source row (keeps OOD unseen)."""
    ood_groups = set(df.loc[df.source.isin(ood_sources), "group"])
    bad = df.group.isin(ood_groups) & ~df.source.isin(ood_sources)
    return df[~bad].reset_index(drop=True), int(bad.sum())


def frozen_hashes(df: pd.DataFrame) -> dict[str, str]:
    out = {}
    for name in ("test", "ood"):
        hs = sorted(df[df.split == name]["text"].map(text_hash))
        out[name] = hashlib.sha256("\n".join(hs).encode()).hexdigest()
        out[f"{name}_rows"] = str(len(hs))
    return out


def main() -> None:
    cfg = yaml.safe_load((ROOT / "configs" / "data.yaml").read_text())
    stats: dict[str, Any] = {}
    df = assemble(cfg)
    stats["assembled"] = len(df)
    df, stats["judge"] = verify_with_judge(df)
    df, stats["dedup"] = dedup(df)
    # OOD sources first (before balancing), then balance the rest, then final in-dist split
    noisy = noisy_attack_labels(df, cfg["build"]["noisy_sources"])
    stats["noisy_attack_labels_dropped"] = int(noisy.sum())
    df = df[~noisy].reset_index(drop=True)
    df["group"] = cluster_groups(df)
    df, stats["ood_neighbours_dropped"] = drop_ood_neighbours(
        df, cfg["splits"]["ood_holdout_sources"]
    )
    df = assign_splits(df, cfg)
    df = balance(df, cfg["build"]["hard_negative_share"], cfg["splits"]["seed"])
    df = df.sample(frac=1, random_state=cfg["splits"]["seed"]).reset_index(drop=True)
    pairs = leakage_pairs(df)
    stats["leakage_pairs"] = len(pairs)
    out = ROOT / cfg["build"]["out"]
    df.to_parquet(out, index=False)
    (ROOT / "data" / "frozen.json").write_text(json.dumps(frozen_hashes(df), indent=2) + "\n")
    (ROOT / "data" / "build_stats.json").write_text(json.dumps(stats, indent=2, default=str) + "\n")
    from agentshield.data.report import write_report

    write_report(df, stats, ROOT / cfg["build"]["report"])
    print(json.dumps({k: v for k, v in stats.items() if k != "judge"}, indent=2))
    print(df.groupby(["split", "label"]).size().unstack(fill_value=0))


if __name__ == "__main__":
    main()
