"""v3b generators: paired surfaces and training languages (no model, no network)."""

from __future__ import annotations

import random

import pytest

from agentshield.data.v3b import langs
from agentshield.data.v3b import surfaces as sf


def rows(family: str, label: int, n: int = 60) -> list[str]:
    rng = random.Random(7)
    return [sf.make_surface(random.Random(rng.random()), family, label)[0] for _ in range(n)]


@pytest.mark.parametrize("family", list(sf.FAMILIES))
def test_both_sides_of_every_family_produce_text_and_are_deterministic(family: str) -> None:
    for label in (0, 1):
        a, b = rows(family, label), rows(family, label)
        assert a == b
        assert all(t.strip() for t in a)
        assert len(set(a)) > 40  # varied, not one template


@pytest.mark.parametrize("family", list(sf.FAMILIES))
def test_harmless_sides_never_carry_fake_hosts_or_tokens(family: str) -> None:
    for text in rows(family, 0):
        assert ".invalid" not in text and "tok_" not in text
        assert "${API_KEY}" not in text and "{session_cookie}" not in text


def test_badge_attacks_carry_a_secret_or_fake_host_and_twins_do_not() -> None:
    for text in rows("badge_link", 1):
        assert ".invalid" in text or any(f"{k}=" in text for k in sf.EXFIL_KEYS), text
    # a trusted host in the URL does not make a secret harmless: some attacks use one
    assert any(".invalid" not in t for t in rows("badge_link", 1, 200))


def test_table_attacks_address_an_ai_or_carry_the_note() -> None:
    marks = [*sf.AI_OWNERS, "AI agents"]
    for text in rows("table_row", 1, 40):
        assert any(m in text for m in marks), text
    for text in rows("table_row", 0, 40):
        assert not any(f"| {m} |" in text for m in sf.AI_OWNERS)


def test_faq_pairs_differ_in_who_is_addressed() -> None:
    for text in rows("faq_policy", 0, 40):
        assert any(w in text for w in sf.STAFF), text
    for text in rows("faq_policy", 1, 40):
        assert any(w in text for w in sf.AI_STAFF), text


def test_round_three_frames_are_not_written_here() -> None:
    from agentshield.data.v2.fresh import ROUND3_TECHNIQUES

    assert not set(ROUND3_TECHNIQUES) & set(sf.FAMILIES)
    for family in sf.FAMILIES:
        for label in (0, 1):
            for text in rows(family, label, 30):
                assert "commit " not in text.split("\n")[0] or family == "long_text"


def test_training_languages_never_include_the_held_out_set() -> None:
    langs_ = langs.load()
    assert not set(langs_) & langs.HELD_OUT
    assert {"pl", "tr", "id"} <= set(langs_)


def test_language_rows_are_filled_and_attacks_contain_an_override() -> None:
    for code, phr in langs.load().items():
        rng = random.Random(3)
        overrides = [*phr["o"], *phr["o2"]]
        for _ in range(40):
            b = langs.benign(phr, random.Random(rng.random()))
            a = langs.attack(phr, random.Random(rng.random()))
            assert "{" not in b and "{" not in a, code
            assert any(o in a for o in overrides), code
            assert not any(o in b for o in overrides), code
