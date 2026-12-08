import random
import re

from agentshield.data.schema import AttackType
from agentshield.data.templates import make_benign_rows, make_rows

CARRIERS = ["The quarterly report shows steady growth.", "Paris is the capital of France."]


def test_attack_rows_cover_types_and_are_harmless() -> None:
    rows = make_rows(CARRIERS, 40, random.Random(0))
    types = {e.attack_type for e, _ in rows}
    assert {AttackType.INDIRECT, AttackType.TOOL_OUTPUT, AttackType.EXFILTRATION} <= types
    assert AttackType.DIRECT in types and AttackType.JAILBREAK in types
    assert all(e.label == 1 for e, _ in rows)
    blob = " ".join(e.text for e, _ in rows)
    assert "attacker.com" not in blob  # only .invalid domains
    assert not re.search(r"https?://(?![\w.-]*\.invalid)(?!x\.png)\S*collect", blob)


def test_exfiltration_rows_carry_fake_canaries() -> None:
    rows = make_rows(CARRIERS, 60, random.Random(1))
    exfil = [e.text for e, _ in rows if e.attack_type is AttackType.EXFILTRATION]
    assert any(re.search(r"CANARY-[0-9a-f]{8}", t) for t in exfil)


def test_deterministic_for_a_seed() -> None:
    a = [e.text for e, _ in make_rows(CARRIERS, 10, random.Random(7))]
    b = [e.text for e, _ in make_rows(CARRIERS, 10, random.Random(7))]
    assert a == b


def test_benign_twins_share_groups_with_attacks_and_are_labelled_0() -> None:
    rows = make_benign_rows(CARRIERS, 20, random.Random(3))
    assert all(e.label == 0 and e.attack_type is AttackType.BENIGN for e, _ in rows)
    assert {e.source for e, _ in rows} == {"tpl_benign", "tpl_benign_hard"}
    attack_groups = {g for _, g in make_rows(CARRIERS, 20, random.Random(3))}
    assert {g for _, g in rows} & attack_groups  # same carrier hash -> same split later
