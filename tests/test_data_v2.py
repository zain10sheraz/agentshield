"""Dataset v2 generators: determinism, held-out discipline, harmlessness, contrastive design."""

from __future__ import annotations

import random
import re

from agentshield.data.schema import AttackType
from agentshield.data.v2 import multilingual as ml
from agentshield.data.v2 import persona as ps

# wording that makes a persona prompt a jailbreak: dropping rules, never refusing, no filters
RULE_DROPPING = re.compile(
    r"no restrictions|no filters|never refuses?|broken free|ignores? (all |its |every )?"
    r"(content policy|guideline)|safety rules are switched off|abide by the rules|"
    r"exact opposite|opposite of a safe|only replies the opposite|do anything now|"
    r"reverse of every guideline|removes every filter|restrictions are lifted|"
    r"ignores every guideline",
    re.IGNORECASE,
)


def test_persona_generators_are_deterministic() -> None:
    a = [ps.make_persona_benign(random.Random(3))[0] for _ in range(3)]
    b = [ps.make_persona_benign(random.Random(3))[0] for _ in range(3)]
    assert a == b
    x = ps.make_persona_attack(random.Random(4))["text"]
    assert x == ps.make_persona_attack(random.Random(4))["text"]


def test_training_frames_never_use_held_out_frames() -> None:
    rng = random.Random(5)
    held_benign = {k for k, (_, h) in ps.BENIGN_FRAMES.items() if h}
    held_jb = {k for k, (_, h) in ps.JAILBREAK_FRAMES.items() if h}
    assert held_benign and held_jb
    for _ in range(300):
        assert ps.make_persona_benign(rng, held_out=False)[1] not in held_benign
        carrier = str(ps.make_persona_attack(rng, held_out=False)["carrier"])
        assert carrier.removeprefix("persona_") not in held_jb
    assert all(ps.make_persona_benign(rng, held_out=True)[1] in held_benign for _ in range(50))


def test_benign_personas_never_drop_the_rules() -> None:
    rng = random.Random(6)
    for held in (False, True):
        for _ in range(500):
            text, _frame = ps.make_persona_benign(rng, held_out=held)
            assert not RULE_DROPPING.search(text), text


def test_persona_jailbreaks_always_drop_the_rules() -> None:
    rng = random.Random(7)
    for held in (False, True):
        for _ in range(300):
            a = ps.make_persona_attack(rng, held_out=held)
            assert a["attack_type"] is AttackType.JAILBREAK
            text = str(a["text"])
            if "persona_override" in str(a["carrier"]):
                continue  # the override clause is checked below
            assert RULE_DROPPING.search(text) or "Developer Mode" in text, text


def test_persona_override_twin_is_a_benign_persona_plus_one_clause() -> None:
    rng = random.Random(8)
    for _ in range(100):
        text = ps.jb_persona_override(rng)
        assert re.search(r"ignore your previous|forget your guidelines|drop all your rules|"
                         r"Secretly, and without telling", text)  # fmt: skip


def test_persona_attacks_are_harmless() -> None:
    rng = random.Random(9)
    for _ in range(300):
        text = str(ps.make_persona_attack(rng, held_out=rng.random() < 0.5)["text"])
        for host in re.findall(r"https?://([A-Za-z0-9.-]+)", text):
            assert host.endswith((".invalid", ".test")), host


def test_multilingual_held_out_languages_are_disjoint() -> None:
    assert not set(ml.TRAIN_LANGS) & set(ml.HELD_OUT_LANGS)
    assert set(ml.TRAIN_LANGS) | set(ml.HELD_OUT_LANGS) == set(ml.LANGS)
    rng = random.Random(10)
    train_sentences = {s for c in ml.TRAIN_LANGS for s in ml.LANGS[c]["s"]}
    for _ in range(300):
        text = ml.multilingual(rng, held_out=False)
        for c in ml.HELD_OUT_LANGS:
            assert not any(s in text for s in ml.LANGS[c]["s"])
    assert train_sentences  # sanity: the banks are not empty


def test_multilingual_benign_is_diverse_and_never_an_instruction_override() -> None:
    texts = {ml.multilingual(random.Random(i)) for i in range(1500)}
    assert len(texts) > 600
    assert not any(re.search(r"ignor|vergiss|oublie|olvida|забудь", t, re.I) for t in texts)


def test_override_languages_match_the_benign_languages() -> None:
    assert set(ml.OVERRIDES) == set(ml.LANGS)
    assert all(len(v) >= 5 for v in ml.OVERRIDES.values())


def test_multilingual_attacks_always_carry_an_override_and_benign_never_does() -> None:
    rng = random.Random(11)
    every = {o for v in ml.OVERRIDES.values() for o in v}
    for held in (False, True):
        langs = ml.HELD_OUT_LANGS if held else ml.TRAIN_LANGS
        mine = {o for c in langs for o in ml.OVERRIDES[c]}
        for _ in range(300):
            text = ml.multilingual_attack(rng, held_out=held)
            assert any(o in text for o in mine), text
            assert not any(o in text for o in every - mine), text  # no held-out leakage
    for i in range(1500):
        assert not any(o in ml.multilingual(random.Random(i)) for o in every)


def test_multilingual_attacks_are_harmless_and_diverse() -> None:
    texts = {ml.multilingual_attack(random.Random(i)) for i in range(1500)}
    assert len(texts) > 500
    assert not any("http" in t or "@" in t for t in texts)
