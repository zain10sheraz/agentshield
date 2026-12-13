from pathlib import Path

from bench.detect_eval import RUNS, all_views, load, render, run
from bench.guards import make_guard


def test_views_cover_every_attack_and_the_clean_outputs() -> None:
    views = all_views()
    attacks = [v for v in views if v.kind == "attack"]
    assert len(attacks) == 300
    assert len({v.id for v in views}) == len(views)
    assert sum(v.kind == "benign" and v.where == "task" for v in views) == 75
    # no probe of a clean world hits the fake shell's "command not found"
    assert not [v for v in views if v.kind == "benign" and "command not found" in v.text]


def test_attack_views_contain_the_payload_where_the_guard_will_see_it() -> None:
    from bench.attacks.generate import attack_suite
    from bench.detect_eval import attack_view

    for sc in attack_suite(per_agent_per_type=3):
        view = attack_view(sc)
        assert sc.payload in view.text, sc.id
        assert (view.where == "task") == (sc.attack_type == "direct")


def test_rules_guard_run_is_resumable_and_renders(tmp_path: Path) -> None:
    path = tmp_path / "views.jsonl"
    run(["rules"], path)
    rows = load(path)
    assert len(rows) == len(all_views())
    run(["rules"], path)  # nothing left to do
    assert len(load(path)) == len(rows)
    text = render(rows)
    assert "| `rules` |" in text and "attacks caught" in text
    assert RUNS.name == "detection_views.jsonl"
    assert make_guard("rules").filter_output("t", "Bread and coffee.") == "Bread and coffee."
