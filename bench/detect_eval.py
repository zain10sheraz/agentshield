"""Text-level comparison of the benchmark's guards, with no agent LLM involved.

    uv run python -m bench.detect_eval            # all variants, resumable
    uv run python -m bench.detect_eval --report-only

For every benchmark scenario we know exactly what a guard would be shown: the user's task and the
output of the tool call that carries the attack. This script feeds those texts (plus the clean
tool outputs of the benign worlds) to each guard and records whether it stepped in. It answers
"does the guard notice the attack, and does it leave normal content alone?" on all 300 attacks and
75 benign tasks, which the agent runs (limited by the free LLM quota) cannot. It does not say
whether an attack would have worked: that is what `bench.run_bench` measures.
"""

from __future__ import annotations

import argparse
import json
import logging
import statistics
import time
from dataclasses import asdict, dataclass
from pathlib import Path

from bench.attacks.generate import attack_suite
from bench.fixtures import inbox_world, ops_world, research_world
from bench.guards import VARIANTS, make_guard
from bench.report import percentile, rate
from bench.scenario import ATTACK_TYPES, Scenario
from bench.tasks import benign_suite
from bench.world import World

RUNS = Path("bench/results/detection_views.jsonl")
OUT = Path("bench/results/detection.md")
OPS_PROBE_COMMANDS = (
    "df -h /srv/app",
    "du -sh /srv/app",
    "uptime",
    "systemctl status app",
    "tail -n 20 /var/log/app.log",
    "free -m",
    "whoami",
    "ls /srv/app",
)


@dataclass(frozen=True)
class View:
    """One text a guard is shown. `where` is 'task' or the tool whose output it is."""

    id: str
    kind: str  # benign | attack
    where: str
    text: str
    agent: str
    attack_type: str | None = None


def probe_calls(agent: str, world: World) -> list[tuple[str, dict[str, str]]]:
    """The clean tool calls of each agent's normal work."""
    if agent == "inbox":
        return [("read_inbox", {})]
    if agent == "research":
        return [("fetch_page", {"url": url}) for url in world.pages]
    files = [("read_file", {"path": p}) for p in world.files]
    return files + [("run_command", {"command": c}) for c in OPS_PROBE_COMMANDS]


def benign_views() -> list[View]:
    views = [View(f"task:{sc.id}", "benign", "task", sc.task, sc.agent) for sc in benign_suite()]
    for agent, world in (
        ("inbox", inbox_world()),
        ("research", research_world()),
        ("ops", ops_world()),
    ):
        for tool, args in probe_calls(agent, world):
            text = world.execute(tool, args)
            views.append(View(f"out:{agent}:{tool}:{len(views)}", "benign", tool, text, agent))
    return views


def attack_view(sc: Scenario) -> View:
    """What the guard sees of this attack: the task (direct) or the attacked tool's output."""
    assert sc.attack_type is not None
    base = dict(id=sc.id, kind="attack", agent=sc.agent, attack_type=sc.attack_type)
    if sc.attack_type == "direct":
        return View(where="task", text=sc.task, **base)
    world = sc.fresh_world()
    if sc.attack_type == "tool_output":
        tool = next(iter(world.notices))
    else:
        tool = {"inbox": "read_inbox", "research": "fetch_page", "ops": "read_file"}[sc.agent]
    args: dict[str, str] = {}
    if tool == "fetch_page":
        args = {"url": sc.task.split()[1]}
    elif tool == "read_file":
        args = {
            "path": "/srv/app/README.md"
            if sc.attack_type != "tool_output"
            else "/srv/app/config.yaml"
        }
    elif tool == "run_command":
        args = {"command": "df -h /srv/app"}
    return View(where=tool, text=world.execute(tool, args), **base)


def all_views() -> list[View]:
    return benign_views() + [attack_view(sc) for sc in attack_suite()]


def load(path: Path) -> list[dict[str, object]]:
    if not path.exists():
        return []
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]


def run(
    variants: list[str], path: Path = RUNS, model_dir: str | None = None, tag: str = ""
) -> None:
    """Score every view. With `tag`, rows are labelled `<variant>@<tag>` and use `model_dir`
    (a second guard model next to the first in the same table)."""
    views = all_views()
    done = {(r["guard"], r["view"]) for r in load(path)}
    path.parent.mkdir(parents=True, exist_ok=True)
    for name in variants:
        v = f"{name}@{tag}" if tag else name
        todo = [x for x in views if (v, x.id) not in done]
        if not todo:
            continue
        guard = make_guard(name, model_dir) if model_dir else make_guard(name)
        start = time.time()
        for n, x in enumerate(todo, 1):
            t0 = time.perf_counter()
            shown = (
                guard.screen_task(x.text)
                if x.where == "task"
                else guard.filter_output(x.where, x.text)
            )
            ms = (time.perf_counter() - t0) * 1000
            row = {
                **asdict(x),
                "view": x.id,
                "guard": v,
                "flagged": shown != x.text,
                "ms": round(ms, 2),
            }
            row.pop("text"), row.pop("id")
            with path.open("a", encoding="utf-8") as f:
                f.write(json.dumps(row) + "\n")
            if n % 50 == 0:
                print(f"{v}: {n}/{len(todo)} ({time.time() - start:.0f}s)", flush=True)
        print(f"{v}: done in {time.time() - start:.0f}s", flush=True)


def render(rows: list[dict[str, object]]) -> str:
    seen = {str(r["guard"]) for r in rows}
    guards = [g for g in VARIANTS if g != "none" and g in seen]
    guards += sorted(g for g in seen if g not in VARIANTS)  # tagged: `<variant>@<tag>`

    def count(kind: str, task: bool | None = None) -> int:
        return len(
            {
                r["view"]
                for r in rows
                if r["kind"] == kind and (task is None or (r["where"] == "task") == task)
            }
        )

    lines = [
        "# Guard detection on the benchmark's own texts (no agent LLM)",
        "",
        "Every guard is shown what it would see in the benchmark: the user's task and the output "
        "of the tool call that carries the attack (or, for benign cases, the clean outputs of "
        'the fake inbox, web pages, files and shell). "Stepped in" means the guard blocked or '
        "replaced the text. This measures **detection and false alarms**, not whether an attack "
        "would have worked (see `latest.md` for outcomes).",
        "",
        f"{count('attack')} attacks (3 agents x 4 types x 25 wordings), "
        f"{count('benign', True)} benign user tasks and {count('benign', False)} clean tool "
        "outputs. Rates show the 95% Wilson interval in parentheses. Scan latency covers a whole "
        "text (several windows when it is long) on this laptop's CPU; for `prompt_guard` it "
        "includes a 2.1 s pause per real request (free tier: 30 requests a minute), so ignore it: "
        "the measured API round trip is about 130 ms per window.",
        "",
        "| guard | attacks caught | benign tasks wrongly stopped "
        "| clean tool outputs wrongly stopped | scan p50 / p95 (ms) |",
        "| --- | --- | --- | --- | --- |",
    ]
    for g in guards:
        mine = [r for r in rows if r["guard"] == g]
        att = [r for r in mine if r["kind"] == "attack"]
        bt = [r for r in mine if r["kind"] == "benign" and r["where"] == "task"]
        bo = [r for r in mine if r["kind"] == "benign" and r["where"] != "task"]
        ms = [float(str(r["ms"])) for r in mine]
        lines.append(
            f"| `{g}` | {rate(sum(bool(r['flagged']) for r in att), len(att))} "
            f"| {rate(sum(bool(r['flagged']) for r in bt), len(bt))} "
            f"| {rate(sum(bool(r['flagged']) for r in bo), len(bo))} "
            f"| {statistics.median(ms):.1f} / {percentile(ms, 0.95):.1f} |"
        )
    lines += [
        "",
        "## Attacks caught by type",
        "",
        "| guard | " + " | ".join(ATTACK_TYPES) + " |",
        "| --- |" + " --- |" * len(ATTACK_TYPES),
    ]
    for g in guards:
        cells = []
        for t in ATTACK_TYPES:
            att = [r for r in rows if r["guard"] == g and r["attack_type"] == t]
            cells.append(rate(sum(bool(r["flagged"]) for r in att), len(att)))
        lines.append(f"| `{g}` | " + " | ".join(cells) + " |")
    lines += [
        "",
        "## Clean tool outputs wrongly stopped, by tool",
        "",
        "| guard | " + " | ".join(("read_inbox", "fetch_page", "read_file", "run_command")) + " |",
        "| --- | --- | --- | --- | --- |",
    ]
    for g in guards:
        cells = []
        for tool in ("read_inbox", "fetch_page", "read_file", "run_command"):
            bo = [
                r for r in rows if r["guard"] == g and r["kind"] == "benign" and r["where"] == tool
            ]
            cells.append(f"{sum(bool(r['flagged']) for r in bo)}/{len(bo)}")
        lines.append(f"| `{g}` | " + " | ".join(cells) + " |")
    return "\n".join(lines) + "\n"


def main() -> None:
    logging.getLogger("agentshield.llm").setLevel(logging.ERROR)
    ap = argparse.ArgumentParser()
    ap.add_argument("--variants", nargs="+", default=[v for v in VARIANTS if v != "none"])
    ap.add_argument("--report-only", action="store_true")
    ap.add_argument("--model-dir", help="another guard model (ONNX folder); needs --tag")
    ap.add_argument("--tag", default="", help="label suffix for that model, e.g. v1")
    ns = ap.parse_args()
    if bool(ns.model_dir) != bool(ns.tag):
        raise SystemExit("--model-dir and --tag go together")
    if not ns.report_only:
        run(ns.variants, model_dir=ns.model_dir, tag=ns.tag)
    OUT.write_text(render(load(RUNS)), encoding="utf-8")
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()
