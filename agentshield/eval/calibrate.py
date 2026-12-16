"""Pick the guard's threshold for your own traffic.

The shipped threshold (0.5) was chosen on our data. On text from a source the model never saw, the
share of harmless texts it flags can be higher than on our test set (about 5% on our held-out
sources, more on some styles), and a threshold calibrated on one distribution does not carry over
to another (ADR 0011). So the one number you control in production is the threshold, and the right
way to set it is to measure on *your* harmless traffic. This module holds the pure logic;
`scripts/calibrate_threshold.py` is the command.

`score` for a text is the guard's highest window score, or 1.0 when a rule fires (rules do not
depend on the threshold).
"""

from __future__ import annotations

import math
from collections.abc import Sequence

DEFAULT_GRID = (0.05, 0.1, 0.2, 0.3, 0.5, 0.7, 0.9, 0.95, 0.99)


def rate_at(scores: Sequence[float], threshold: float) -> float:
    """Share of texts flagged at `threshold` (score >= threshold)."""
    if not scores:
        return math.nan
    return sum(s >= threshold for s in scores) / len(scores)


def threshold_for_fpr(harmless_scores: Sequence[float], target_fpr: float) -> float:
    """The lowest threshold (4 decimals) at which at most `target_fpr` of the harmless texts are
    flagged. Lowest, because every point of threshold you give away costs attack recall.

    A text is flagged when its score is at least the threshold. If so many texts score 1.0 (a rule
    fires) that no threshold gets under the target, 1.0 comes back and the caller should read the
    measured rate."""
    if not harmless_scores:
        raise ValueError("need at least one harmless text")
    if not 0.0 <= target_fpr < 1.0:
        raise ValueError("target_fpr must be in [0, 1)")
    allowed = math.floor(target_fpr * len(harmless_scores))
    cut = sorted(harmless_scores, reverse=True)[
        allowed
    ]  # the highest score that must stay unflagged
    t = (math.floor(round(cut * 10_000, 6)) + 1) / 10_000
    while t <= cut:  # float rounding: never let the text at `cut` be flagged
        t += 1e-4
    return min(round(t, 4), 1.0)


def smallest_measurable_fpr(n: int) -> float:
    """With `n` harmless texts, one false alarm is 1/n: the sample cannot resolve less."""
    return 1.0 / n if n else math.nan


def table(
    harmless: Sequence[float], attacks: dict[str, Sequence[float]], grid: Sequence[float]
) -> list[str]:
    cols = " | ".join(f"recall on {name}" for name in attacks)
    lines = [
        f"| threshold | harmless flagged (yours) | {cols} |",
        f"| --- | --- | {' | '.join('---' for _ in attacks)} |",
    ]
    for t in grid:
        recalls = " | ".join(f"{100 * rate_at(s, t):.1f}%" for s in attacks.values())
        lines.append(f"| {t} | {100 * rate_at(harmless, t):.1f}% | {recalls} |")
    return lines
