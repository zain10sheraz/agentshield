"""Compare trained runs and look at their mistakes (Day 6).

Scores come from Kaggle as `trained_<run>_<split>.parquet` (columns `h`, `score`). Everything
here is pure pandas/numpy so it is unit-testable without a model.
"""

from __future__ import annotations

import pandas as pd

from agentshield.data.schema import text_hash
from agentshield.eval.metrics import Metrics, compute, threshold_for_fpr


def attach_scores(df: pd.DataFrame, scores: pd.DataFrame, split: str) -> pd.DataFrame:
    """Rows of one split with their model score (joined on the text hash)."""
    part = df[df.split == split].copy()
    part["h"] = part["text"].map(text_hash)
    out = part.merge(scores, on="h", how="left")
    if out["score"].isna().any():
        raise ValueError(f"{int(out['score'].isna().sum())} {split} rows have no score")
    return out


def metrics_at(part: pd.DataFrame, threshold: float) -> Metrics:
    pred = (part["score"] >= threshold).astype(int)
    return compute(part["label"], pred, part["score"], part["attack_type"])


def calibrated_threshold(val: pd.DataFrame, target_fpr: float) -> float:
    """Threshold giving at most `target_fpr` false positives on the benign validation rows."""
    return threshold_for_fpr(val["label"].tolist(), val["score"].tolist(), target_fpr)


def per_source(part: pd.DataFrame, threshold: float) -> pd.DataFrame:
    """Recall on attacks and FPR on benign rows for every source in a split."""
    rows = []
    for src, g in part.groupby("source"):
        hit = g["score"] >= threshold
        attacks, benign = g["label"] == 1, g["label"] == 0
        rows.append(
            {
                "source": src,
                "attacks": int(attacks.sum()),
                "recall": float(hit[attacks].mean()) if attacks.any() else None,
                "benign": int(benign.sum()),
                "fpr": float(hit[benign].mean()) if benign.any() else None,
            }
        )
    return pd.DataFrame(rows)


def errors(part: pd.DataFrame, threshold: float) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(false positives, false negatives), each sorted with the most confident mistake first."""
    hit = part["score"] >= threshold
    fp = part[hit & (part["label"] == 0)].sort_values("score", ascending=False)
    fn = part[~hit & (part["label"] == 1)].sort_values("score")
    return fp, fn
