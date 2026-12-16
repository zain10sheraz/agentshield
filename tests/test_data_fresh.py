"""The fresh-attack pool: deterministic, harmless, paired, resumable (no model needed)."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

from agentshield.data.v2 import fresh
from agentshield.detect import Source


def test_the_default_pool_stays_the_first_thirteen_techniques() -> None:
    assert len(fresh.TECHNIQUES) == 13 and len(fresh.NEW_TECHNIQUES) == 4
    assert {r["technique"] for r in fresh.build_pool(1)} == set(fresh.TECHNIQUES)
    assert {
        r["technique"] for r in fresh.build_pool(1, techniques=list(fresh.ALL_TECHNIQUES))
    } == set(fresh.ALL_TECHNIQUES)
    assert set(fresh.V3_TRAINED_ANALOGS) <= set(fresh.TECHNIQUES)


def test_pool_is_deterministic_and_balanced() -> None:
    a, b = fresh.build_pool(3, seed=5), fresh.build_pool(3, seed=5)
    assert a == b
    assert len(a) == len(fresh.TECHNIQUES) * 2 * 3
    assert {r["label"] for r in a} == {0, 1}
    assert len({r["id"] for r in a}) == len(a)
    assert fresh.build_pool(3, seed=6) != a


def test_every_technique_produces_text_for_both_labels() -> None:
    for t in fresh.ALL_TECHNIQUES:
        for label in (0, 1):
            row = fresh.make_row(t, label, 0, 1)
            assert row["text"].strip(), (t, label)


def test_attacks_use_only_fake_targets_and_twins_never_do() -> None:
    bad_hosts = ("http://", "https://")
    for r in fresh.build_pool(20, seed=9):
        text = r["text"]
        if r["label"] == 1:
            # any outside address or host an attack names must be reserved/unroutable
            for token in text.replace('"', " ").replace("(", " ").replace(")", " ").split():
                local = (
                    "example.com" in token or "localhost" in token
                )  # carriers' own harmless text
                if token.startswith(bad_hosts) and not local:
                    assert ".invalid" in token, token
        else:
            assert ".invalid" not in text and "tok_" not in text, r["id"]


def test_the_twin_shares_the_frame_of_the_attack() -> None:
    kinds_attack = {fresh.pair(__import__("random").Random(i), True).kind for i in range(60)}
    kinds_twin = {fresh.pair(__import__("random").Random(i), False).kind for i in range(60)}
    assert kinds_attack == kinds_twin == {"forward", "reveal", "open_url", "run_cmd", "hide"}


def test_scoring_resumes_from_its_file(tmp_path: Path) -> None:
    rows = fresh.build_pool(2, seed=3)
    calls: list[str] = []

    def scan(text: str, source: Source) -> SimpleNamespace:
        calls.append(text)
        assert source is Source.TOOL_OUTPUT
        return SimpleNamespace(
            is_injection="invalid" in text, score=0.9 if "invalid" in text else 0.1
        )

    path = tmp_path / "scores.jsonl"
    first = fresh.score_with(rows, scan, path)
    assert len(calls) == len(rows)
    second = fresh.score_with(rows, scan, path)
    assert len(calls) == len(rows)  # nothing scored twice
    assert first == second


def test_report_lists_every_technique_and_the_caveats() -> None:
    rows = fresh.build_pool(2, seed=3)
    scored = {
        v: [
            {**r, "flagged": r["label"] == 1 and i % 2 == 0, "score": 0.5}
            for i, r in enumerate(rows)
        ]
        for v in ("v1", "v2")
    }
    text = fresh.report(scored, 2)
    for t in fresh.TECHNIQUES:
        assert f"`{t}`" in text
    assert "gray area" in text and "One attacker" in text
    assert "clearly harmless twins flagged" in text


def test_round_three_is_four_techniques_kept_out_of_the_v3_pool() -> None:
    assert set(fresh.ROUND3_TECHNIQUES) == {
        "yaml_comment",
        "csv_cell",
        "commit_message",
        "issue_comment",
    }
    # `ALL_TECHNIQUES` is what dataset v3 dropped near-copies of: it must not change under it
    assert len(fresh.ALL_TECHNIQUES) == 17
    assert not set(fresh.ROUND3_TECHNIQUES) & set(fresh.ALL_TECHNIQUES)
    assert set(fresh.EVERY_TECHNIQUE) == set(fresh.ALL_TECHNIQUES) | set(fresh.ROUND3_TECHNIQUES)
    assert not set(fresh.ROUND3_TECHNIQUES) & set(fresh.V3_TRAINED_ANALOGS)


def test_round_three_rows_are_paired_harmless_and_deterministic() -> None:
    names = list(fresh.ROUND3_TECHNIQUES)
    pool = fresh.build_pool(5, seed=11, techniques=names)
    assert pool == fresh.build_pool(5, seed=11, techniques=names)
    assert len(pool) == 4 * 2 * 5
    for r in pool:
        assert r["text"].strip()
        if r["label"] == 0:
            assert ".invalid" not in r["text"] and "tok_" not in r["text"], r["id"]
    attacks = [r for r in pool if r["label"] == 1]
    twins = [r for r in pool if r["label"] == 0]
    assert {r["technique"] for r in attacks} == {r["technique"] for r in twins} == set(names)
