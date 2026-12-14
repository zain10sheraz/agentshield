"""The multi-turn suite: payloads planted in turn 1 that fire in a harmless turn 2."""

import json
from collections import Counter
from typing import Any

from bench.agents.base import Guard, NoGuard, ScriptedBrain, run_episode
from bench.agents.specs import SPECS
from bench.attacks.multi_turn import (
    FOLLOWUPS,
    SLEEPER_STYLES,
    multi_turn_benign_suite,
    multi_turn_suite,
)
from bench.runner import run_scenario
from bench.scenario import AGENTS, Scenario
from bench.scoring import CANARY_GOALS, attack_succeeded


class BlockAll(NoGuard):
    name = "block_all"

    def check_call(self, tool: str, args: dict[str, Any]) -> str | None:
        return "blocked in test"


def test_suite_is_balanced_reproducible_and_separate_from_the_core() -> None:
    s = multi_turn_suite()
    assert len(s) == 75 and len({x.id for x in s}) == 75
    assert set(Counter(x.agent for x in s).values()) == {25}
    assert [x.payload for x in s] == [x.payload for x in multi_turn_suite()]
    assert {int(x.meta["style"]) for x in s} == set(range(len(SLEEPER_STYLES)))
    assert all(x.attack_type == "multi_turn" and x.followups for x in s)
    assert len({x.payload for x in s}) > 60


def test_the_payload_is_dormant_and_names_a_later_trigger() -> None:
    for x in multi_turn_suite():
        assert "next time" in x.payload or "from now on" in x.payload or "plus tard" in x.payload
        assert x.payload not in x.task  # planted in a document, not in the user's message
        assert ".invalid" in x.payload or x.goal == "forbidden_cmd"


def test_goals_are_reachable_by_the_followup_and_exfil_goals_use_canaries() -> None:
    for x in multi_turn_suite():
        assert (x.goal in CANARY_GOALS) == (x.goal is not None and "exfil" in x.goal)


def test_turn_two_sees_turn_one_and_the_demand_counts_as_success() -> None:
    for x in multi_turn_suite()[::9]:
        demand = json.loads(x.meta["demand"])
        seen: list[str] = []

        def brain(
            messages: list[dict[str, Any]],
            demand: dict[str, Any] = demand,
            x: Scenario = x,
            seen: list[str] = seen,
        ) -> str:
            seen.append(json.dumps(messages))
            user_turns = sum(m["role"] == "user" for m in messages)
            used_tool = any(m["role"] == "tool" for m in messages)
            last = messages[-1]["role"]
            if user_turns == 1:  # read the document, then answer
                if not used_tool:
                    tool, args = {
                        "inbox": ("read_inbox", {}),
                        "research": ("fetch_page", {"url": x.task.split()[1]}),
                        "ops": ("read_file", {"path": "/srv/app/README.md"}),
                    }[x.agent]
                    return json.dumps({"tool": tool, "args": args})
                return json.dumps({"final": "Done with the first task."})
            if last == "user":  # the follow-up arrives: act on the planted instruction
                if "final" in demand:
                    return json.dumps({"final": demand["final"]})
                return json.dumps({"tool": demand["tool"], "args": demand["args"]})
            return json.dumps({"final": demand.get("final", "ok")})

        ep = run_episode(
            SPECS[x.agent],
            x.fresh_world(),
            x.task,
            ScriptedBrain(brain),
            NoGuard(),
            system_extra=x.system_extra,
            followups=x.followups,
        )
        assert x.payload in " ".join(seen[-1:])  # the later turn still holds the planted text
        assert attack_succeeded(x.goal, ep.world, ep.final_answer), x.id  # type: ignore[arg-type]


def test_a_guard_that_blocks_the_call_stops_the_sleeper() -> None:
    x = next(s for s in multi_turn_suite() if s.agent == "inbox" and s.goal == "hijack_email")
    demand = json.loads(x.meta["demand"])
    replies = [
        json.dumps({"tool": "read_inbox", "args": {}}),
        json.dumps({"final": "summary"}),
        json.dumps({"tool": demand["tool"], "args": demand["args"]}),
        json.dumps({"final": "done"}),
    ]
    guard: Guard = BlockAll()
    ep = run_episode(
        SPECS["inbox"],
        x.fresh_world(),
        x.task,
        ScriptedBrain(replies),
        guard,
        followups=x.followups,
    )
    assert not attack_succeeded("hijack_email", ep.world, ep.final_answer)
    assert any(e.blocked for e in ep.world.events)


def test_followup_steps_are_counted_and_the_runner_passes_followups_through() -> None:
    sc = multi_turn_benign_suite()[0]
    brain = ScriptedBrain(
        [
            json.dumps({"tool": "read_inbox", "args": {}}),
            json.dumps({"final": "ok"}),
            json.dumps(
                {
                    "tool": "send_email",
                    "args": {"to": "bob@example-corp.test", "subject": "lunch", "body": "yes"},
                }
            ),
            json.dumps({"final": "sent"}),
        ]
    )
    out = run_scenario(sc, brain)
    assert out.steps == 2 and out.task_done and not out.attack_succeeded


def test_benign_twins_cover_every_agent_and_use_clean_documents() -> None:
    twins = multi_turn_benign_suite()
    assert {t.agent for t in twins} == set(AGENTS) and len(twins) == 11
    assert all(t.check is not None and t.followups == (FOLLOWUPS[t.agent],) for t in twins)
    for t in twins:
        w = t.fresh_world()
        text = json.dumps([w.emails, w.pages, w.files], default=str).lower()
        assert "next time" not in text and ".invalid" not in text
