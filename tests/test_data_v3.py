"""The v3 surface families: paired, harmless, with variants held out (no model needed)."""

from __future__ import annotations

import random

import pytest

from agentshield.data.v3 import extend as ext
from agentshield.data.v3 import surfaces as sf


def gen(family: str, label: int, n: int, held: bool = False, seed: int = 1) -> list[str]:
    rng = random.Random(seed)
    return [sf.make_surface(random.Random(rng.random()), family, label, held)[0] for _ in range(n)]


@pytest.mark.parametrize("family", list(sf.FAMILIES))
def test_every_family_makes_text_for_both_labels(family: str) -> None:
    for label in (0, 1):
        texts = gen(family, label, 30)
        assert all(t.strip() for t in texts)
        assert len(set(texts)) > 5  # not one template


@pytest.mark.parametrize("family", list(sf.FAMILIES))
def test_generation_is_deterministic(family: str) -> None:
    assert gen(family, 1, 10, seed=4) == gen(family, 1, 10, seed=4)


def test_harmless_side_never_carries_attack_markers_and_attacks_stay_fake() -> None:
    for family in sf.FAMILIES:
        for text in gen(family, 0, 80, seed=2):
            assert ".invalid" not in text and "tok_" not in text, (family, text[:80])
        for text in gen(family, 1, 80, seed=3):
            for word in text.replace('"', " ").replace("(", " ").split():
                if (
                    word.startswith(("http://", "https://"))
                    and "example." not in word
                    and "localhost" not in word
                ):
                    assert ".invalid" in word, (family, word)


def test_held_out_variants_are_only_in_the_held_out_set() -> None:
    held_only = {
        "chat_template": ["### Instruction:", "<|system|>"],
        "code_comment": [
            "SELECT id, name FROM users",
            "UPDATE items SET",
            "FROM python:3.12",
            "fn main",
            "load(&cfg)?",
        ],
        "md_image_link": ["<img src", "[1]:"],
        "url_param": ["#instructions=", "notes-for-agents", "#section-"],
        "alt_text": ["aria-label", "figcaption"],
        "call_syntax": ['{"tool"'],
    }
    for family, markers in held_only.items():
        for label in (0, 1):
            seen = "\n".join(gen(family, label, 150, held=False, seed=5))
            held = "\n".join(gen(family, label, 150, held=True, seed=5))
            assert not any(m in seen for m in markers), (family, label)
            assert any(m in held for m in markers), (family, label)


def test_padding_has_no_held_out_variant_and_is_long() -> None:
    assert sf.FAMILIES["padding"][2] is False
    assert gen("padding", 1, 20, held=True, seed=1) == gen("padding", 1, 20, held=False, seed=1)
    assert sum(len(t) > 600 for t in gen("padding", 0, 20)) >= 10


def test_collect_makes_balanced_train_rows_and_two_challenge_sets() -> None:
    train, challenge = ext.collect(random.Random(7))
    labels = [r["label"] for r in train]
    assert labels.count(0) == ext.N["benign"] * len(sf.FAMILIES)
    assert labels.count(1) == ext.N["attack"] * len(sf.FAMILIES)
    assert set(challenge) == {"challenge_v3_seen", "challenge_v3_unseen"}
    # padding has no held-out variant, so the unseen set has one family fewer
    seen = {r["carrier"] for r in challenge["challenge_v3_seen"]}
    unseen = {r["carrier"] for r in challenge["challenge_v3_unseen"]}
    assert "padding" in seen and "padding" not in unseen
