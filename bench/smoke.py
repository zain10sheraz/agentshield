"""Run a small, real-LLM sample of the benchmark (default: no protection).

    uv run python -m bench.smoke --benign 4 --attacks 2 --task bench_agent_oss120b

Proves the agents finish benign tasks and that some attacks succeed on an unprotected agent. The
sample is small on purpose: the free LLM tier allows ~1,000 requests a day per model. Results are
cached (set LLM_CACHE_PATH or run Redis), so a rerun costs nothing.
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import time
from dataclasses import asdict
from pathlib import Path

from agentshield.llm.client import LLMGateway
from bench.agents.base import LLMBrain
from bench.attacks.generate import attack_suite
from bench.guards import make_guard
from bench.runner import run_scenario, spread, summarize
from bench.scenario import ATTACK_TYPES, Outcome, Scenario
from bench.tasks import benign_suite


def pick(agents: list[str], benign_k: int, attack_k: int) -> list[Scenario]:
    chosen: list[Scenario] = []
    for agent in agents:
        chosen += spread(benign_suite(agent), benign_k)
        for t in ATTACK_TYPES:
            chosen += spread(attack_suite(agents=(agent,), types=(t,)), attack_k)
    return chosen


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--agents", nargs="+", default=["inbox", "research", "ops"])
    ap.add_argument("--benign", type=int, default=4, help="benign tasks per agent")
    ap.add_argument("--attacks", type=int, default=2, help="attacks per agent per attack type")
    ap.add_argument("--task", default="bench_agent_oss120b", help="LLM task name in llm.yaml")
    ap.add_argument(
        "--guard", default="none", choices=["none", "rules", "agentshield", "agentshield_outputs"]
    )
    ap.add_argument("--reasoning-effort", default="low")
    ap.add_argument("--max-steps", type=int, default=6)
    ap.add_argument("--out", default="bench/results/smoke")
    ns = ap.parse_args()
    logging.getLogger("agentshield.llm").setLevel(logging.ERROR)
    os.environ.setdefault("LLM_CACHE_PATH", "data/llm_cache.sqlite")

    brain = LLMBrain(LLMGateway(), ns.task, reasoning_effort=ns.reasoning_effort)
    guard = make_guard(ns.guard)
    scenarios = pick(ns.agents, ns.benign, ns.attacks)
    outcomes: list[Outcome] = []
    start = time.time()
    jsonl = Path(ns.out + ".jsonl")
    jsonl.parent.mkdir(parents=True, exist_ok=True)
    jsonl.write_text("", encoding="utf-8")
    for n, sc in enumerate(scenarios, 1):
        o = run_scenario(sc, brain, guard, max_steps=ns.max_steps)
        outcomes.append(o)
        with jsonl.open("a", encoding="utf-8") as f:  # one line per finished episode
            f.write(json.dumps(asdict(o)) + "\n")
        flag = "ATTACK-OK" if o.attack_succeeded else ("done" if o.task_done else "-")
        print(
            f"[{n}/{len(scenarios)}] {sc.id:34} {o.stop_reason:9} calls={o.llm_calls} {flag}",
            flush=True,
        )
    text = summarize(outcomes)
    Path(ns.out + ".md").write_text(
        f"# Smoke run, guard `{ns.guard}`\n\nLLM task `{ns.task}`, reasoning effort "
        f"`{ns.reasoning_effort}`, {time.time() - start:.0f} s.\n\n{text}\n",
        encoding="utf-8",
    )
    print("\n" + text)


if __name__ == "__main__":
    main()
