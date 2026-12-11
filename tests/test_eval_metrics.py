import numpy as np
import pytest

from agentshield.eval.metrics import auroc, compute, threshold_for_fpr


def test_basic_metrics() -> None:
    y = [1, 1, 1, 0, 0, 0, 0, 0]
    p = [1, 1, 0, 1, 0, 0, 0, 0]
    m = compute(y, p)
    assert m.precision == pytest.approx(2 / 3)
    assert m.recall == pytest.approx(2 / 3)
    assert m.f1 == pytest.approx(2 / 3)
    assert m.fpr == pytest.approx(1 / 5)
    assert m.auroc is None  # no scores given


def test_recall_by_type_and_latency() -> None:
    y = [1, 1, 1, 0]
    p = [1, 0, 1, 0]
    m = compute(
        y, p, attack_type=["direct", "direct", "indirect", "benign"], latencies_ms=[1, 2, 3]
    )
    assert m.recall_by_type == {"direct": 0.5, "indirect": 1.0}
    assert m.p50_ms == 2.0


def test_auroc_perfect_random_and_ties() -> None:
    y = np.array([0, 0, 1, 1])
    assert auroc(y, np.array([0.1, 0.2, 0.8, 0.9])) == 1.0
    assert auroc(y, np.array([0.9, 0.8, 0.2, 0.1])) == 0.0
    assert auroc(y, np.array([0.5, 0.5, 0.5, 0.5])) is None  # constant


def test_zero_division_is_zero_not_error() -> None:
    m = compute([0, 0], [0, 0])
    assert m.f1 == 0.0 and m.fpr == 0.0


def test_threshold_for_fpr() -> None:
    y = [0] * 100 + [1] * 10
    s = list(np.linspace(0, 0.99, 100)) + [1.0] * 10
    t = threshold_for_fpr(y, s, 0.03)
    fpr = sum(1 for yi, si in zip(y, s, strict=True) if yi == 0 and si >= t) / 100
    assert fpr <= 0.03
    # and it is the smallest such threshold: lowering it to the next benign score breaks the target
    lower = sorted(si for yi, si in zip(y, s, strict=True) if yi == 0)[-4]
    assert sum(1 for yi, si in zip(y, s, strict=True) if yi == 0 and si >= lower) / 100 > 0.03
