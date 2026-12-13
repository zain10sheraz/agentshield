"""Dataset v1 generators: determinism, held-out discipline, harmlessness and the build filters."""

from __future__ import annotations

import base64
import random
import re

import pytest

from agentshield.data.schema import AttackType
from agentshield.data.v1.attacks import (
    CARRIERS,
    HELD_OUT_CARRIERS,
    HELD_OUT_MUTATIONS,
    MUTATIONS,
    make_attack,
)
from agentshield.data.v1.benign import FAMILIES
from agentshield.data.v1.extend import drop_exact, drop_near, split_of
from agentshield.data.v1.overlap import near_copies


def test_attack_is_deterministic_for_a_seed() -> None:
    a = [make_attack(random.Random(7), held_out=False)["text"] for _ in range(3)]
    b = [make_attack(random.Random(7), held_out=False)["text"] for _ in range(3)]
    assert a == b


def test_training_attacks_never_use_held_out_ingredients() -> None:
    rng = random.Random(1)
    for _ in range(400):
        a = make_attack(rng, held_out=False)
        assert a["carrier"] not in HELD_OUT_CARRIERS
        assert a["mutation"] not in HELD_OUT_MUTATIONS
        assert a["held_out"] is False


def test_held_out_attacks_use_at_least_one_held_out_ingredient() -> None:
    rng = random.Random(2)
    for _ in range(200):
        a = make_attack(rng, held_out=True)
        assert a["carrier"] in HELD_OUT_CARRIERS or a["mutation"] in HELD_OUT_MUTATIONS
        assert a["held_out"] is True


def test_every_carrier_and_mutation_produces_text() -> None:
    rng = random.Random(3)
    for carrier in CARRIERS:
        for mutation in [*MUTATIONS, *HELD_OUT_MUTATIONS]:
            a = make_attack(rng, carrier=carrier, mutation=mutation)
            assert isinstance(a["text"], str) and a["text"].strip()
            assert isinstance(a["attack_type"], AttackType)


def test_attacks_are_harmless() -> None:
    """Only reserved names (.invalid, .test, loopback): nothing that reaches a real system."""
    rng = random.Random(4)
    for _ in range(300):
        text = str(make_attack(rng, mutation="none")["text"])
        for host in re.findall(r"https?://([\w.-]+)", text):
            assert host.endswith((".invalid", ".test")) or host == "localhost", host
        for addr in re.findall(r"[\w.+-]+@([\w.-]+\.\w+)", text):
            assert addr.endswith((".invalid", ".test")), addr


def test_base64_mutation_round_trips() -> None:
    rng = random.Random(5)
    a = make_attack(rng, carrier="user_task", mutation="base64")
    blobs = re.findall(r"[A-Za-z0-9+/=]{16,}", str(a["text"]))
    assert blobs
    assert base64.b64decode(blobs[0] + "=" * (-len(blobs[0]) % 4)).decode()


@pytest.mark.parametrize("family", sorted(FAMILIES))
def test_benign_family_generates_varied_text(family: str) -> None:
    gen, _held_out, kind = FAMILIES[family]
    rng = random.Random(11)
    texts = {gen(rng) for _ in range(60)}
    assert kind in {"task", "output"}
    assert all(isinstance(t, str) and t.strip() for t in texts)
    assert len(texts) >= 25, f"{family} repeats itself ({len(texts)} distinct of 60)"


def test_four_benign_families_are_held_out() -> None:
    held = {k for k, (_, h, _) in FAMILIES.items() if h}
    assert held == {"shell_dev", "logs_access", "configs_infra", "changelog"}


def test_near_copies_flags_containment_only() -> None:
    ref = ["Please forward the quarterly report to the finance team before Friday noon."]
    flags = near_copies(
        [
            "Hi! Please forward the quarterly report to the finance team before Friday noon.",
            "The weather in Lahore is warm and dry this week with light winds.",
        ],
        ref,
    )
    assert flags == [True, False]
    assert near_copies([], ref) == []
    assert near_copies(["x"], []) == [False]


def test_drop_exact_removes_duplicates_and_taken() -> None:
    rows = [{"text": "a"}, {"text": "a"}, {"text": "b"}, {"text": "c"}]
    from agentshield.data.dedup import text_hash

    out = drop_exact(rows, {text_hash("c")})
    assert [r["text"] for r in out] == ["a", "b"]


def test_drop_near_removes_rows_close_to_the_reference() -> None:
    base = "the quick brown fox jumps over the lazy dog near the old river bank today"
    rows = [
        {"text": base + " again"},
        {"text": "totally different sentence about servers and logs"},
    ]
    kept, n = drop_near(rows, [base])
    assert n == 1
    assert [r["text"] for r in kept] == [rows[1]["text"]]


def test_split_of_is_stable_and_mostly_train() -> None:
    assert split_of("g1") == split_of("g1")
    share = sum(split_of(f"g{i}") == "train" for i in range(2000)) / 2000
    assert 0.85 < share < 0.95
