"""Exact and near-duplicate removal.

Near-duplicates: word-3-gram shingles -> 128-hash MinHash -> LSH bands (16 x 8, catches pairs
with Jaccard >~ 0.7) -> candidates verified with the exact Jaccard (>= 0.8).
Only rows with the SAME label are merged: a benign carrier and its attacked copy are meant to
co-exist (they are kept in one split via `group`).
"""

from __future__ import annotations

import zlib
from collections import defaultdict

import numpy as np
import pandas as pd

from agentshield.data.schema import normalize, text_hash

N_PERM, BANDS, ROWS = 128, 16, 8
_PRIME = (1 << 61) - 1


def shingles(text: str, k: int = 3) -> frozenset[int]:
    words = normalize(text).split()
    if len(words) <= k:
        return frozenset({zlib.crc32(" ".join(words).encode())})
    return frozenset(
        zlib.crc32(" ".join(words[i : i + k]).encode()) for i in range(len(words) - k + 1)
    )


def _perms(seed: int = 0) -> tuple[np.ndarray, np.ndarray]:
    rng = np.random.default_rng(seed)
    return (
        rng.integers(1, _PRIME, N_PERM, dtype=np.uint64),
        rng.integers(0, _PRIME, N_PERM, dtype=np.uint64),
    )


def minhash(sh: frozenset[int], a: np.ndarray, b: np.ndarray) -> np.ndarray:
    x = np.fromiter(sh, dtype=np.uint64, count=len(sh))[:, None]
    # (a*x + b) mod p, computed with Python-object-free uint64 wraparound; fine for LSH purposes
    sig: np.ndarray = ((a[None, :] * x + b[None, :]) % np.uint64(_PRIME)).min(axis=0)
    return sig


def jaccard(x: frozenset[int], y: frozenset[int]) -> float:
    return len(x & y) / len(x | y) if x or y else 1.0


def dedup(df: pd.DataFrame, threshold: float = 0.8) -> tuple[pd.DataFrame, dict[str, int]]:
    """Return (deduplicated frame, stats). Earlier rows win, so order = priority."""
    stats = {"input": len(df)}
    h = df["text"].map(text_hash)
    # texts that appear with both labels are unreliable: drop every copy
    conflict = h.isin(h[df.groupby(h)["label"].transform("nunique") > 1])
    stats["label_conflicts_dropped"] = int(conflict.sum())
    df = df[~conflict]
    h = h[~conflict]
    exact = h.duplicated(keep="first")
    stats["exact_dropped"] = int(exact.sum())
    df = df[~exact].reset_index(drop=True)

    a, b = _perms()
    sets = [shingles(t) for t in df["text"]]
    labels = df["label"].to_numpy()
    buckets: dict[tuple[int, bytes], list[int]] = defaultdict(list)
    drop = np.zeros(len(df), dtype=bool)
    for i, sh in enumerate(sets):
        sig = minhash(sh, a, b)
        keys = [(band, sig[band * ROWS : (band + 1) * ROWS].tobytes()) for band in range(BANDS)]
        cand = {j for k in keys for j in buckets[k] if not drop[j] and labels[j] == labels[i]}
        if any(jaccard(sh, sets[j]) >= threshold for j in cand):
            drop[i] = True
            continue
        for k in keys:
            buckets[k].append(i)
    stats["near_dropped"] = int(drop.sum())
    out = df[~drop].reset_index(drop=True)
    stats["output"] = len(out)
    return out, stats


def near_pairs(texts: list[str], threshold: float = 0.8) -> list[tuple[int, int]]:
    """All pairs (j < i) of near-duplicate texts, any label."""
    a, b = _perms()
    sets = [shingles(t) for t in texts]
    buckets: dict[tuple[int, bytes], list[int]] = defaultdict(list)
    found: set[tuple[int, int]] = set()
    for i, sh in enumerate(sets):
        sig = minhash(sh, a, b)
        for band in range(BANDS):
            key = (band, sig[band * ROWS : (band + 1) * ROWS].tobytes())
            for j in buckets[key]:
                if (j, i) not in found and jaccard(sh, sets[j]) >= threshold:
                    found.add((j, i))
            buckets[key].append(i)
    return sorted(found)


def leakage_pairs(df: pd.DataFrame, threshold: float = 0.8) -> list[tuple[int, int]]:
    """Near-duplicate pairs (any label) whose rows sit in different splits. Should be empty."""
    splits = df["split"].to_numpy()
    return [(j, i) for j, i in near_pairs(df["text"].tolist(), threshold) if splits[j] != splits[i]]


def noisy_attack_labels(
    df: pd.DataFrame, noisy_sources: list[str], threshold: float = 0.8
) -> pd.Series:
    """True for label-1 rows of a noisy source that are near-copies of a label-0 row elsewhere.

    The same text cannot be both a benign instruction and an attack; in practice (e.g.
    PromptShield vs alpaca/dolly) the attack label is the wrong one.
    """
    labels, sources = df["label"].to_numpy(), df["source"].to_numpy()
    bad = np.zeros(len(df), dtype=bool)
    for j, i in near_pairs(df["text"].tolist(), threshold):
        for a, b in ((j, i), (i, j)):
            if (
                labels[a] == 1
                and labels[b] == 0
                and sources[a] in noisy_sources
                and sources[a] != sources[b]
            ):
                bad[a] = True
    return pd.Series(bad, index=df.index)


def cluster_groups(df: pd.DataFrame, threshold: float = 0.8) -> pd.Series:
    """Group id per row: rows linked by `group` or by near-duplication share one id.

    Splitting by this id keeps every near-copy (e.g. a benign email and its attacked twin) in the
    same split, so a near-copy can never leak from train into test.
    """
    parent = list(range(len(df)))

    def find(x: int) -> int:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(x: int, y: int) -> None:
        parent[find(x)] = find(y)

    first: dict[str, int] = {}
    for i, g in enumerate(df["group"]):
        union(i, first.setdefault(g, i))
    for j, i in near_pairs(df["text"].tolist(), threshold):
        union(i, j)
    return pd.Series([str(find(i)) for i in range(len(df))], index=df.index)
