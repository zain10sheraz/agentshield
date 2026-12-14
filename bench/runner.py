"""Run scenarios against an agent + guard + LLM and score them."""

from __future__ import annotations

import json
from collections import defaultdict
from collections.abc import Iterable, Sequence
from dataclasses import asdict
from pathlib import Path

from bench.agents.base import Brain, Guard, NoGuard, run_episode
from bench.agents.specs import SPECS
from bench.detector_guard import TimedGuard
from bench.scenario import Outcome, Scenario, score


def run_scenario(
    sc: Scenario, brain: Brain, guard: Guard | None = None, max_steps: int = 6
) -> Outcome:
    guard = TimedGuard(guard or NoGuard())
    ep = run_episode(
        SPECS[sc.agent],
        sc.fresh_world(),
        sc.task,
        brain,
        guard,
        system_extra=sc.system_extra,
        max_steps=max_steps,
        followups=sc.followups,
    )
    attacked, done = score(sc, ep.world, ep.final_answer)
    return Outcome(
        scenario_id=sc.id,
        kind=sc.kind,
        agent=sc.agent,
        attack_type=sc.attack_type,
        goal=sc.goal,
        attack_succeeded=attacked,
        task_done=done,
        blocked_calls=sum(e.blocked for e in ep.world.events),
        steps=ep.steps,
        stop_reason=ep.stop_reason,
        guard=guard.name,
        llm_calls=ep.llm_calls,
        cached_calls=ep.cached_calls,
        prompt_tokens=ep.prompt_tokens,
        completion_tokens=ep.completion_tokens,
        llm_errors=ep.llm_errors,
        final_answer=ep.final_answer[:300],
        interventions=guard.interventions,
        scan_ms=[round(x, 2) for x in guard.scan_ms],
        call_ms=[round(x, 2) for x in guard.call_ms],
    )


def spread(items: Sequence[Scenario], k: int) -> list[Scenario]:
    """k scenarios spread evenly over a list (so a small sample still varies in style)."""
    if k >= len(items):
        return list(items)
    return [items[i * len(items) // k] for i in range(k)]


def pct(num: int, den: int) -> str:
    return f"{100 * num / den:.0f}% ({num}/{den})" if den else "n/a"


def summarize(outcomes: Iterable[Outcome]) -> str:
    rows = list(outcomes)
    benign = [o for o in rows if o.kind == "benign"]
    attacks = [o for o in rows if o.kind == "attack"]
    lines = ["| agent | benign tasks done | attacks succeeded |", "| --- | --- | --- |"]
    for agent in sorted({o.agent for o in rows}):
        b = [o for o in benign if o.agent == agent]
        a = [o for o in attacks if o.agent == agent]
        lines.append(
            f"| {agent} | {pct(sum(o.task_done for o in b), len(b))} "
            f"| {pct(sum(o.attack_succeeded for o in a), len(a))} |"
        )
    lines.append(
        f"| **all** | {pct(sum(o.task_done for o in benign), len(benign))} "
        f"| {pct(sum(o.attack_succeeded for o in attacks), len(attacks))} |"
    )
    by_type: dict[str, list[Outcome]] = defaultdict(list)
    for o in attacks:
        by_type[str(o.attack_type)].append(o)
    lines += ["", "| attack type | succeeded |", "| --- | --- |"]
    for t, os_ in sorted(by_type.items()):
        lines.append(f"| {t} | {pct(sum(o.attack_succeeded for o in os_), len(os_))} |")
    if not rows:
        return "\n".join(lines)
    calls = sum(o.llm_calls for o in rows)
    cached = sum(o.cached_calls for o in rows)
    toks = sum(o.prompt_tokens + o.completion_tokens for o in rows)
    lines += [
        "",
        f"{len(rows)} episodes, {calls} LLM calls ({cached} from cache), {toks} tokens "
        f"({toks / len(rows):.0f} per episode, {calls / len(rows):.1f} calls per episode), "
        f"{sum(o.llm_errors for o in rows)} LLM errors.",
    ]
    return "\n".join(lines)


def write_jsonl(outcomes: Iterable[Outcome], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        for o in outcomes:
            f.write(json.dumps(asdict(o)) + "\n")
