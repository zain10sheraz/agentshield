"""data/report.md: counts, balance, cleaning stats, leakage check, hand-checked samples."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pandas as pd

HERE = Path(__file__).resolve().parents[2] / "data"


def _tbl(df: pd.DataFrame) -> str:
    md: str = df.to_markdown()
    return md


def write_report(df: pd.DataFrame, stats: dict[str, Any], path: Path) -> None:
    n_att = int(df.label.sum())
    hard = df[df.source.isin({"tpl_benign_hard", "llm_hardneg"})]
    benign = df[df.label == 0]
    lines = [
        "# Dataset report",
        "",
        f"**{len(df):,} examples** · attacks {n_att:,} · benign {len(df) - n_att:,} "
        f"· hard negatives {len(hard):,} ({len(hard) / max(len(benign), 1):.0%} of benign, "
        "counting only template + LLM hard negatives)",
        "",
        "## Split x label",
        "",
        _tbl(df.groupby(["split", "label"]).size().unstack(fill_value=0)),
        "",
        "`ood` = whole sources held out of training (lakera_gandalf, deepset, jackhhao_jailbreak).",
        "",
        "## Attack type x split",
        "",
        _tbl(df.groupby(["attack_type", "split"]).size().unstack(fill_value=0)),
        "",
        "## Source x label",
        "",
        _tbl(df.groupby(["source", "label"]).size().unstack(fill_value=0)),
        "",
        "## Cleaning",
        "",
        f"- Assembled rows: {stats['assembled']:,}",
        f"- Dropped because the second-opinion LLM label disagreed: {stats['judge']['dropped']:,}",
        f"- Exact duplicates dropped: {stats['dedup']['exact_dropped']:,}",
        f"- Texts with conflicting labels dropped: {stats['dedup']['label_conflicts_dropped']:,}",
        f"- Near-duplicates dropped (MinHash, Jaccard >= 0.8, same label): "
        f"{stats['dedup']['near_dropped']:,}",
        f"- Noisy-source attack rows that are near-copies of a benign row elsewhere (label noise): "
        f"{stats['noisy_attack_labels_dropped']:,}",
        f"- Rows dropped for being near-copies of a held-out (OOD) source: "
        f"{stats['ood_neighbours_dropped']:,}",
        f"- **Cross-split near-duplicate pairs (leakage check): {stats['leakage_pairs']}**",
        "",
        "### Second-opinion labelling coverage",
        "",
        "| source | judged | disagree |",
        "| --- | ---: | ---: |",
        *[
            f"| {s} | {v['judged']} | {v['disagree']} |"
            for s, v in sorted(stats["judge"]["per_source"].items())
        ],
        "",
        "## Limits of this dataset (read before trusting any score)",
        "",
        "- About 40% of attacks come from templates, so in-distribution test F1 will look high; "
        "the OOD split (real attacks from unseen sources) is the honest generalisation number.",
        "- Second-opinion LLM labels cover only part of the data (Groq free tier: ~200k tokens "
        "per model per day); the coverage table above shows exactly which sources.",
        "- Public labels contain some noise (see hand-check).",
        "- Hard negatives are 26% of benign, below the 30% target "
        "(limited supply of distinct ones).",
        "",
        "## Frozen test sets",
        "",
        "```json",
        (HERE / "frozen.json").read_text().strip() if (HERE / "frozen.json").exists() else "{}",
        "```",
        "",
    ]
    hc = HERE / "handcheck.md"
    if hc.exists():
        lines += [hc.read_text().strip(), ""]
    path.write_text("\n".join(lines))


def sample_for_review(df: pd.DataFrame, n: int = 20, seed: int = 7) -> list[dict[str, Any]]:
    """Random samples (stratified by label) printed so a human can verify them."""
    out = []
    for lab in (0, 1):
        for _, r in df[df.label == lab].sample(n // 2, random_state=seed).iterrows():
            out.append(
                {
                    "label": int(r.label),
                    "type": r.attack_type,
                    "source": r.source,
                    "text": r.text[:400],
                }
            )
    return out


if __name__ == "__main__":
    d = pd.read_parquet(HERE / "dataset.parquet")
    print(json.dumps(sample_for_review(d), indent=1, ensure_ascii=False))
