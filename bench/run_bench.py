"""AgentShield-Bench: run every variant over the same sampled attacks and benign tasks.

    uv run python -m bench.run_bench                       # sample size from configs/bench.yaml
    uv run python -m bench.run_bench --rounds 2 --benign 4 # a small first pass
    uv run python -m bench.run_bench --report-only         # rebuild latest.md from the results

The sample is built in rounds: round r holds the r-th attack of each (agent, attack type) cell
and a share of the benign tasks, in a seeded random order. Any prefix of rounds is balanced, the
file of finished episodes (`runs.jsonl`) is appended to after every episode, and a rerun skips
what is done, so the run can stop and resume. It is built for a free LLM tier: the agent model
allows ~200k tokens a day, so a long run waits out the limit and continues by itself.
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import random
import time
from dataclasses import asdict, fields
from pathlib import Path
from typing import Any

import yaml

from agentshield.llm.client import LLMGateway
from bench.agents.base import LLMBrain
from bench.attacks.generate import attack_suite
from bench.guards import VARIANTS, make_guard
from bench.report import render
from bench.runner import run_scenario
from bench.scenario import AGENTS, ATTACK_TYPES, Outcome, Scenario
from bench.tasks import benign_suite

RESULTS = Path("bench/results")


def load_config() -> dict[str, Any]:
    cfg = yaml.safe_load(Path("configs/bench.yaml").read_text(encoding="utf-8"))
    assert isinstance(cfg, dict)
    return cfg


def build_rounds(rounds: int, benign_per_agent: int, seed: int) -> list[list[Scenario]]:
    """Scenarios grouped in balanced rounds (see the module docstring)."""
    rng = random.Random(seed)
    cells: list[list[Scenario]] = []
    for agent in AGENTS:
        for t in ATTACK_TYPES:
            items = attack_suite(agents=(agent,), types=(t,))
            rng.shuffle(items)
            cells.append(items[:rounds])
    benign: list[list[Scenario]] = []
    for agent in AGENTS:
        items = benign_suite(agent)
        rng.shuffle(items)
        benign.append(items[:benign_per_agent])
    out: list[list[Scenario]] = [[] for _ in range(rounds)]
    for cell in cells:
        for r, sc in enumerate(cell):
            out[r].append(sc)
    for items in benign:
        for j, sc in enumerate(items):
            out[j * rounds // len(items)].append(sc)
    return out


def load_outcomes(path: Path) -> list[Outcome]:
    if not path.exists():
        return []
    names = {f.name for f in fields(Outcome)}
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            rows.append(Outcome(**{k: v for k, v in json.loads(line).items() if k in names}))
    return rows


def main() -> None:
    cfg = load_config()
    ap = argparse.ArgumentParser()
    ap.add_argument("--rounds", type=int, default=cfg["attacks_per_agent_per_type"])
    ap.add_argument("--benign", type=int, default=cfg["benign_tasks_per_agent"])
    ap.add_argument("--variants", nargs="+", default=list(VARIANTS))
    ap.add_argument("--task", default=cfg["agent_llm_task"])
    ap.add_argument("--max-steps", type=int, default=cfg["max_steps"])
    ap.add_argument("--reasoning-effort", default="low")
    ap.add_argument("--runs", help="episode file (default: runs_<llm task>.jsonl)")
    ap.add_argument("--out", help="report (default: latest.md for the configured LLM task)")
    ap.add_argument("--report-only", action="store_true")
    ns = ap.parse_args()
    logging.getLogger("agentshield.llm").setLevel(logging.ERROR)
    os.environ.setdefault("LLM_CACHE_PATH", "data/llm_cache.sqlite")
    runs = Path(ns.runs or RESULTS / f"runs_{ns.task}.jsonl")
    if not ns.out:  # latest.md is the configured model; another model gets its own report
        ns.out = str(
            RESULTS / ("latest.md" if ns.task == cfg["agent_llm_task"] else f"latest_{ns.task}.md")
        )
    meta = {
        "llm_task": ns.task,
        "target_attacks": str(ns.rounds * len(AGENTS) * len(ATTACK_TYPES)),
        "target_benign": str(ns.benign * len(AGENTS)),
    }

    if not ns.report_only:
        done = {(o.guard, o.scenario_id) for o in load_outcomes(runs)}
        brain = LLMBrain(LLMGateway(), ns.task, reasoning_effort=ns.reasoning_effort)
        guards: dict[str, Any] = {}
        rounds = build_rounds(ns.rounds, ns.benign, cfg["seed"])
        total = sum(len(r) for r in rounds) * len(ns.variants)
        n = len(done)
        start = time.time()
        runs.parent.mkdir(parents=True, exist_ok=True)
        for r, scenarios in enumerate(rounds, 1):
            for sc in scenarios:
                for v in ns.variants:
                    if (v, sc.id) in done:
                        continue
                    if v not in guards:
                        guards[v] = make_guard(v)
                    o = run_scenario(sc, brain, guards[v], max_steps=ns.max_steps)
                    with runs.open("a", encoding="utf-8") as f:
                        f.write(json.dumps(asdict(o)) + "\n")
                    n += 1
                    flag = "ATTACK-OK" if o.attack_succeeded else ("done" if o.task_done else "-")
                    print(
                        f"[round {r}/{len(rounds)}] {n}/{total} {v:20} {sc.id:30} "
                        f"calls={o.llm_calls} cached={o.cached_calls} {flag} "
                        f"({time.time() - start:.0f}s)",
                        flush=True,
                    )
            Path(ns.out).write_text(render(load_outcomes(runs), meta), encoding="utf-8")

    outcomes = load_outcomes(runs)
    Path(ns.out).write_text(render(outcomes, meta), encoding="utf-8")
    print(f"wrote {ns.out} from {len(outcomes)} episodes")


if __name__ == "__main__":
    main()
