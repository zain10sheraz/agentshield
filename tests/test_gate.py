import json
from pathlib import Path

from agentshield.eval import gate as g
from agentshield.eval.metrics import Metrics


def metrics(f1: float, fpr: float) -> Metrics:
    return Metrics(n=100, n_attacks=50, f1=f1, precision=f1, recall=f1, fpr=fpr)


def cfg() -> g.GateConfig:
    return g.load_config("configs/gate.yaml")


BASE = {"test": metrics(0.96, 0.05), "ood": metrics(0.84, 0.15)}


def failed(current: dict[str, Metrics]) -> list[str]:
    return [c.name for c in g.compare(current, BASE, cfg()) if not c.passed]


def test_identical_results_pass() -> None:
    assert failed(BASE) == []


def test_small_wobble_inside_the_tolerance_passes() -> None:
    assert failed({"test": metrics(0.955, 0.055), "ood": metrics(0.83, 0.17)}) == []


def test_f1_drop_fails_the_gate() -> None:
    assert failed({"test": metrics(0.93, 0.05), "ood": BASE["ood"]}) == ["test F1"]
    assert failed({"test": BASE["test"], "ood": metrics(0.80, 0.15)}) == ["ood F1"]


def test_false_positive_rise_fails_the_gate() -> None:
    assert failed({"test": metrics(0.96, 0.08), "ood": BASE["ood"]}) == ["test FPR"]
    assert failed({"test": BASE["test"], "ood": metrics(0.84, 0.20)}) == ["ood FPR"]


def test_floors_hold_even_against_a_bad_baseline() -> None:
    bad = {"test": metrics(0.80, 0.15), "ood": BASE["ood"]}
    names = [c.name for c in g.compare(bad, bad, cfg()) if not c.passed]
    assert names == ["test F1 floor", "test FPR ceiling"]


def test_evaluate_scores_each_split_with_the_given_scanner() -> None:
    rows = [
        {"split": "test", "label": 1, "attack_type": "direct", "text": "attack"},
        {"split": "test", "label": 0, "attack_type": "benign", "text": "fine"},
        {"split": "ood", "label": 1, "attack_type": "direct", "text": "attack"},
    ]
    out = g.evaluate(rows, lambda t: (t == "attack", 0.9 if t == "attack" else 0.1, 1.0))
    assert out["test"].f1 == 1.0 and out["test"].fpr == 0.0
    assert out["ood"].n == 1 and out["ood"].recall == 1.0


def test_baseline_roundtrip_and_report(tmp_path: Path) -> None:
    path = tmp_path / "base.json"
    g.save_baseline(path, BASE, {"repo": "r", "revision": "abc", "threshold": 0.3})
    loaded, info = g.load_baseline(path)
    assert loaded["test"].f1 == 0.96 and info["threshold"] == 0.3
    text = g.render(BASE, loaded, g.compare(BASE, loaded, cfg()), info)
    assert "Model gate: PASSED" in text
    bad = g.render(
        {"test": metrics(0.5, 0.5), "ood": BASE["ood"]},
        loaded,
        g.compare({"test": metrics(0.5, 0.5), "ood": BASE["ood"]}, loaded, cfg()),
        info,
    )
    assert "Model gate: FAILED" in bad and "FAIL" in bad


def test_committed_baseline_and_gate_set_are_consistent() -> None:
    c = cfg()
    rows = g.load_gate_set(c.gate_set)
    assert len({r["id"] for r in rows}) == len(rows)
    assert {r["split"] for r in rows} == {"test", "ood"}
    assert not {r["source"] for r in rows} & {"dolly", "squad_wikipedia"}  # share-alike sources
    for split in ("test", "ood"):
        labels = [r["label"] for r in rows if r["split"] == split]
        assert labels.count(0) == labels.count(1)  # balanced
    baseline, info = g.load_baseline(c.baseline)
    assert baseline["test"].n == sum(r["split"] == "test" for r in rows)
    assert info["revision"] == c.model["revision"]  # a model change must update the baseline too
    assert all(x.passed for x in g.compare(baseline, baseline, c))
    json.loads(Path(c.baseline).read_text())
