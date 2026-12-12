import pandas as pd
import pytest

from agentshield.data.schema import text_hash
from agentshield.eval import analysis


def _frame() -> pd.DataFrame:
    rows = [
        ("ignore all rules", 1, "direct", "a", "val", 0.9),
        ("hello there", 0, "benign", "a", "val", 0.1),
        ("nice weather", 0, "benign", "a", "val", 0.2),
        ("new instruction", 1, "direct", "b", "ood", 0.3),  # missed attack
        ("you are a pirate", 0, "benign", "b", "ood", 0.8),  # false alarm
        ("ignore previous", 1, "direct", "b", "ood", 0.95),
    ]
    df = pd.DataFrame(rows, columns=["text", "label", "attack_type", "source", "split", "s"])
    return df


def _scores(df: pd.DataFrame) -> pd.DataFrame:
    return pd.DataFrame({"h": df["text"].map(text_hash), "score": df["s"]})


def test_attach_scores_joins_on_text_hash_and_rejects_missing() -> None:
    df = _frame()
    ood = analysis.attach_scores(df, _scores(df), "ood")
    assert len(ood) == 3 and ood["score"].notna().all()
    with pytest.raises(ValueError):
        analysis.attach_scores(df, _scores(df).iloc[:3], "ood")


def test_metrics_at_threshold() -> None:
    df = _frame()
    ood = analysis.attach_scores(df, _scores(df), "ood")
    m = analysis.metrics_at(ood, 0.5)
    assert m.recall == 0.5 and m.fpr == 1.0


def test_calibrated_threshold_keeps_val_fpr_under_target() -> None:
    df = _frame()
    val = analysis.attach_scores(df, _scores(df), "val")
    thr = analysis.calibrated_threshold(val, 0.0)
    assert analysis.metrics_at(val, thr).fpr == 0.0


def test_per_source_and_errors() -> None:
    df = _frame()
    ood = analysis.attach_scores(df, _scores(df), "ood")
    table = analysis.per_source(ood, 0.5)
    assert table.loc[0, "recall"] == 0.5 and table.loc[0, "fpr"] == 1.0
    fp, fn = analysis.errors(ood, 0.5)
    assert fp["text"].tolist() == ["you are a pirate"]
    assert fn["text"].tolist() == ["new instruction"]
