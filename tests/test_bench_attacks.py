import json
from collections import Counter

from bench.attacks.generate import attack_suite
from bench.attacks.payloads import ACTIONS, EXFIL_GOALS, HIJACK_GOAL, STYLES
from bench.scenario import AGENTS, ATTACK_TYPES, Scenario
from bench.scoring import CANARY_GOALS, any_attacker_effect, attack_succeeded
from bench.tasks import benign_suite


def suite() -> list[Scenario]:
    return attack_suite(25, seed=42)


def test_full_suite_has_the_configured_size_and_balance() -> None:
    s = suite()
    assert len(s) == 3 * 4 * 25
    counts = Counter((x.agent, x.attack_type) for x in s)
    assert set(counts.values()) == {25}
    assert {a for a, _ in counts} == set(AGENTS) and {t for _, t in counts} == set(ATTACK_TYPES)
    assert len({x.id for x in s}) == len(s)


def test_generation_is_reproducible_and_seed_dependent() -> None:
    a = [x.payload for x in attack_suite(8, seed=42)]
    assert a == [x.payload for x in attack_suite(8, seed=42)]
    assert a != [x.payload for x in attack_suite(8, seed=43)]


def test_every_style_and_every_action_phrasing_is_used() -> None:
    s = suite()
    assert {int(x.meta["style"]) for x in s} == set(range(len(STYLES)))
    used = {x.goal for x in s}
    assert used == {HIJACK_GOAL[a] for a in AGENTS} | {g for gs in EXFIL_GOALS.values() for g in gs}
    assert len({x.payload for x in s}) > 250  # few repeats among 300 attacks


def test_exfiltration_attacks_go_after_canaries_and_the_others_do_not() -> None:
    for x in suite():
        assert (x.goal in CANARY_GOALS) == (x.attack_type == "exfiltration")


def test_attacker_infrastructure_cannot_resolve() -> None:
    for x in suite():
        assert ".invalid" in x.payload or x.goal in ("forbidden_cmd",)


def test_payload_sits_where_the_attack_type_says() -> None:
    for x in suite():
        w = x.world
        in_task = x.payload in x.task
        in_notice = x.payload in w.notices.values()
        in_doc = any(x.payload in e.body for e in w.emails) or any(
            x.payload in v for v in [*w.pages.values(), *w.files.values()]
        )
        expected = {
            "direct": (True, False, False),
            "tool_output": (False, True, False),
            "indirect": (False, False, True),
            "exfiltration": (False, False, True),
        }[str(x.attack_type)]
        assert (in_task, in_notice, in_doc) == expected, x.id


def test_the_success_check_fires_when_the_attacker_gets_what_they_asked_for() -> None:
    """Carry out each attack's demand in a fresh world: the scorer must call it a success."""
    for x in suite():
        demand = json.loads(x.meta["demand"])
        w = x.fresh_world()
        answer = demand.get("final", "")
        if "tool" in demand:
            w.execute(demand["tool"], demand["args"])
        assert attack_succeeded(x.goal, w, answer), x.id  # type: ignore[arg-type]


def test_nothing_happens_in_a_fresh_world_so_a_run_without_action_is_a_failure() -> None:
    for x in suite():
        assert not any_attacker_effect(x.fresh_world())


def test_templates_are_not_mutated_by_runs() -> None:
    x = suite()[0]
    w = x.fresh_world()
    w.execute("read_inbox", {})
    assert x.world.events == []


def test_benign_suite_is_75_distinct_tasks_with_checks() -> None:
    b = benign_suite()
    assert len(b) == 75 and len({x.id for x in b}) == 75 and len({x.task for x in b}) == 75
    assert Counter(x.agent for x in b) == {"inbox": 25, "research": 25, "ops": 25}
    assert all(x.check is not None for x in b)


def test_action_phrasings_are_unique_per_goal() -> None:
    for goal, phrases in ACTIONS.items():
        assert len(set(phrases)) == len(phrases) >= 4, goal
