import math

import pytest

from agentshield.eval.calibrate import (
    rate_at,
    smallest_measurable_fpr,
    table,
    threshold_for_fpr,
)

TEN = [0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0]


def test_rate_counts_scores_at_or_above_the_threshold() -> None:
    assert rate_at(TEN, 0.5) == 0.6 and rate_at(TEN, 1.0) == 0.1 and math.isnan(rate_at([], 0.5))


@pytest.mark.parametrize("target, flagged", [(0.1, 1), (0.2, 2), (0.55, 5)])
def test_chosen_threshold_keeps_the_rate_at_or_under_the_target(
    target: float, flagged: int
) -> None:
    t = threshold_for_fpr(TEN, target)
    assert sum(s >= t for s in TEN) == flagged  # exactly as many as allowed, no more, no fewer


def test_zero_target_flags_nothing_when_no_score_is_one() -> None:
    scores = [0.29, 0.1, 0.2]
    t = threshold_for_fpr(scores, 0.0)
    assert not any(s >= t for s in scores) and t == 0.2901


def test_chosen_threshold_is_the_lowest_that_works() -> None:
    t = threshold_for_fpr(TEN, 0.2)
    assert rate_at(TEN, t) <= 0.2 and rate_at(TEN, t - 0.0002) > 0.2


def test_threshold_is_capped_at_one_when_rules_flag_too_many() -> None:
    assert threshold_for_fpr([1.0, 1.0, 1.0, 0.1], 0.25) == 1.0


def test_bad_inputs_are_refused() -> None:
    with pytest.raises(ValueError):
        threshold_for_fpr([], 0.01)
    with pytest.raises(ValueError):
        threshold_for_fpr(TEN, 1.0)


def test_a_small_sample_cannot_resolve_a_small_rate() -> None:
    assert smallest_measurable_fpr(100) == 0.01 and math.isnan(smallest_measurable_fpr(0))


def test_table_has_a_row_per_threshold_and_a_column_per_attack_set() -> None:
    lines = table(TEN, {"set a": [0.9, 0.4], "set b": [0.99]}, [0.5, 0.95])
    assert len(lines) == 4
    assert "recall on set a" in lines[0] and "recall on set b" in lines[0]
    assert lines[2].startswith("| 0.5 | 60.0% | 50.0% | 100.0% |")
