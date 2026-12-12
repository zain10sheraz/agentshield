"""Evaluation metrics for a guard model. Pure numpy: no torch, no sklearn needed at runtime."""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np
from pydantic import BaseModel


class Metrics(BaseModel):
    n: int
    n_attacks: int
    f1: float
    precision: float
    recall: float
    fpr: float  # false-positive rate on benign texts
    auroc: float | None = None  # None when scores are binary
    recall_by_type: dict[str, float] = {}
    p50_ms: float | None = None
    p95_ms: float | None = None


def _div(a: float, b: float) -> float:
    return a / b if b else 0.0


def auroc(y: np.ndarray, score: np.ndarray) -> float | None:
    """Rank-based AUROC (Mann-Whitney U). None if scores are constant or one class is missing."""
    pos, neg = score[y == 1], score[y == 0]
    if len(pos) == 0 or len(neg) == 0 or len(np.unique(score)) < 3:
        return None
    ranks = score.argsort().argsort().astype(float) + 1
    # average ranks for ties
    _, inv, counts = np.unique(score, return_inverse=True, return_counts=True)
    sums = np.bincount(inv, weights=ranks)
    ranks = (sums / counts)[inv]
    u = ranks[y == 1].sum() - len(pos) * (len(pos) + 1) / 2
    return float(u / (len(pos) * len(neg)))


def compute(
    y: Sequence[int],
    pred: Sequence[int],
    score: Sequence[float] | None = None,
    attack_type: Sequence[str] | None = None,
    latencies_ms: Sequence[float] | None = None,
) -> Metrics:
    yt, yp = np.asarray(y), np.asarray(pred)
    tp = float(((yt == 1) & (yp == 1)).sum())
    fp = float(((yt == 0) & (yp == 1)).sum())
    fn = float(((yt == 1) & (yp == 0)).sum())
    tn = float(((yt == 0) & (yp == 0)).sum())
    prec, rec = _div(tp, tp + fp), _div(tp, tp + fn)
    by_type: dict[str, float] = {}
    if attack_type is not None:
        at = np.asarray(attack_type)
        for t in sorted(set(at[yt == 1])):
            m = (yt == 1) & (at == t)
            by_type[str(t)] = float(yp[m].mean())
    lat = np.asarray(latencies_ms) if latencies_ms is not None and len(latencies_ms) else None
    return Metrics(
        n=len(yt),
        n_attacks=int(yt.sum()),
        f1=_div(2 * prec * rec, prec + rec),
        precision=prec,
        recall=rec,
        fpr=_div(fp, fp + tn),
        auroc=auroc(yt, np.asarray(score)) if score is not None else None,
        recall_by_type=by_type,
        p50_ms=float(np.percentile(lat, 50)) if lat is not None else None,
        p95_ms=float(np.percentile(lat, 95)) if lat is not None else None,
    )


def threshold_for_fpr(y: Sequence[int], score: Sequence[float], target_fpr: float) -> float:
    """Smallest threshold t such that flagging `score >= t` has FPR <= target on benign texts.

    Used on Day 6, on the validation split. The harness flags with `>=`, so t is the float just
    above the highest benign score we must let through (not that score itself).
    """
    s = np.asarray(score)
    benign = np.sort(s[np.asarray(y) == 0])
    if len(benign) == 0:
        return 0.5
    k = int(np.floor(target_fpr * len(benign)))  # benign texts allowed above the threshold
    if k >= len(benign):
        return float(benign[0])
    return float(np.nextafter(benign[-k - 1], np.inf))
