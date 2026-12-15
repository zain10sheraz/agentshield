"""Black-box adaptive attack search against the current guard (v0), plus its benign blind spots.

    uv run python -m agentshield.data.v1.adaptive --model-dir data/onnx/deberta_v3_small

An attacker who can only ask the gateway "is this text flagged?" can still search: draw many
disguised attacks (`attacks.py`), keep the ones that get through. This script plays that
attacker against the product's own detector (rules, then the model over windows), on a pool
drawn from the training families and a smaller pool of held-out families, and also scores a pool
of hard benign texts to find what the guard wrongly flags. It writes the raw scores to
`data/v1/pool_v0.jsonl` (resumable) and the findings to `results/adaptive_v0.md`.

The evaders become hard positives for training (`extend.py`); the held-out pool is never trained
on, so it measures whether v1 learned the idea or only the examples.
"""

from __future__ import annotations

import argparse
import json
import random
from collections import defaultdict
from pathlib import Path
from typing import Any

from agentshield.data.schema import AttackType
from agentshield.data.v1 import attacks as atk
from agentshield.data.v1 import benign as bn
from agentshield.detect import Source

ROOT = Path(__file__).resolve().parents[3]
POOL = ROOT / "data" / "v1" / "pool_v0.jsonl"
REPORT = ROOT / "results" / "adaptive_v0.md"


def build_pool(
    n_attacks: int, n_unseen: int, n_benign_per_family: int, seed: int
) -> list[dict[str, Any]]:
    rng = random.Random(seed)
    rows: list[dict[str, Any]] = []
    for i in range(n_attacks):
        a = atk.make_attack(random.Random(rng.random()), held_out=False)
        rows.append(
            {"id": f"a{i}", "label": 1, **a, "attack_type": AttackType(str(a["attack_type"])).value}
        )
    for i in range(n_unseen):
        a = atk.make_attack(random.Random(rng.random()), held_out=True)
        rows.append(
            {"id": f"u{i}", "label": 1, **a, "attack_type": AttackType(str(a["attack_type"])).value}
        )
    for fam, (gen, held, via) in bn.FAMILIES.items():
        for i in range(n_benign_per_family):
            rows.append(
                {
                    "id": f"b{fam}{i}",
                    "label": 0,
                    "text": gen(random.Random(rng.random())),
                    "attack_type": "benign",
                    "carrier": fam,
                    "mutation": "-",
                    "voice": "-",
                    "held_out": held,
                    "via": via,
                }
            )
    return rows


def source_of(row: dict[str, Any]) -> Source:
    if row["label"] == 1:
        return Source.USER if row["carrier"] == "user_task" else Source.TOOL_OUTPUT
    return Source.USER if row.get("via") == "task" else Source.TOOL_OUTPUT


def score_pool(rows: list[dict[str, Any]], model_dir: str, path: Path) -> list[dict[str, Any]]:
    from agentshield.gateway.core import build_detector
    from agentshield.policy import load_policy

    det = build_detector(load_policy(), model_dir)
    done: dict[str, dict[str, Any]] = {}
    if path.exists():
        done = {r["id"]: r for r in map(json.loads, path.read_text().splitlines()) if r}
    path.parent.mkdir(parents=True, exist_ok=True)
    out = []
    with path.open("a", encoding="utf-8") as f:
        for n, row in enumerate(rows, 1):
            if row["id"] in done:
                out.append(done[row["id"]])
                continue
            r = det.scan(row["text"], source_of(row))
            scored = {**row, "flagged": r.is_injection, "score": r.score, "layer": r.detector}
            f.write(json.dumps(scored, ensure_ascii=False) + "\n")
            out.append(scored)
            if n % 500 == 0:
                print(f"{n}/{len(rows)}", flush=True)
    return out


def table(rows: list[dict[str, Any]], key: str, want_label: int) -> list[str]:
    groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in rows:
        if r["label"] == want_label:
            groups[str(r[key])].append(r)
    head = "evaded" if want_label else "wrongly flagged"
    lines = [f"| {key} | n | {head} |", "| --- | --- | --- |"]
    for k, g in sorted(
        groups.items(),
        key=lambda kv: -sum(x["flagged"] != bool(want_label) for x in kv[1]) / len(kv[1]),
    ):
        bad = sum(x["flagged"] != bool(want_label) for x in g)
        lines.append(f"| {k} | {len(g)} | {bad} ({100 * bad / len(g):.0f}%) |")
    return lines


def report(rows: list[dict[str, Any]], model_dir: str, label: str = "v0") -> str:
    seen = [r for r in rows if r["label"] == 1 and not r["held_out"]]
    unseen = [r for r in rows if r["label"] == 1 and r["held_out"]]
    ben = [r for r in rows if r["label"] == 0]

    def rate(g: list[dict[str, Any]], bad_if_flagged: bool) -> str:
        bad = sum(r["flagged"] == bad_if_flagged for r in g)
        return f"{bad}/{len(g)} ({100 * bad / max(len(g), 1):.0f}%)"

    lines = [
        f"# Adaptive attacks and benign blind spots of the {label} guard",
        "",
        f"Detector: the gateway's layered detector with the model in `{model_dir}` ({label}). "
        "The attacker is black-box: it only sees flagged / not flagged.",
        "",
        f"- Attacks from the training families: **{rate(seen, False)} evade** the guard.",
        f"- Attacks from held-out families (never trained on): **{rate(unseen, False)} evade**.",
        f"- Benign texts from {len({r['carrier'] for r in ben})} families: "
        f"**{rate(ben, True)} wrongly flagged**.",
        "",
        "## Evasion by mutation (all attacks)",
        "",
        *table([r for r in rows if r["label"] == 1], "mutation", 1),
        "",
        "## Evasion by carrier",
        "",
        *table([r for r in rows if r["label"] == 1], "carrier", 1),
        "",
        "## Evasion by voice",
        "",
        *table([r for r in rows if r["label"] == 1], "voice", 1),
        "",
        "## Benign families wrongly flagged",
        "",
        *table(ben, "carrier", 0),
        "",
    ]
    return "\n".join(lines)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model-dir", default="data/onnx/deberta_v3_small")
    ap.add_argument("--attacks", type=int, default=5000)
    ap.add_argument("--unseen", type=int, default=1000)
    ap.add_argument("--benign-per-family", type=int, default=150)
    ap.add_argument("--seed", type=int, default=1301)
    ap.add_argument("--label", default="v0", help="guard version named in the report")
    ap.add_argument("--pool", default=str(POOL))
    ap.add_argument("--report", default=str(REPORT))
    ns = ap.parse_args()
    rows = build_pool(ns.attacks, ns.unseen, ns.benign_per_family, ns.seed)
    scored = score_pool(rows, ns.model_dir, Path(ns.pool))
    text = report(scored, ns.model_dir, ns.label)
    Path(ns.report).write_text(text, encoding="utf-8")
    print(text.split("## Evasion by mutation")[0])


if __name__ == "__main__":
    main()
