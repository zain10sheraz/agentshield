"""Greedy black-box attacker: stack disguises on an attack until the guard stops flagging it.

    uv run python -m agentshield.data.v2.stacked --model-dir data/onnx/deberta_v3_small_v1

The random search in `agentshield.data.v1.adaptive` draws each attack independently; this one
adapts. It starts from a voiced attack wrapped in a carrier, asks the product's own detector
(rules, then the model over windows) "flagged?", and while the answer is yes it adds another
disguise (typos, spacing, leetspeak, homoglyphs, zero-width characters, \\uXXXX escapes, a language
switch, a prefix of benign padding) and asks again, for up to `--rounds` rounds. The only feedback
is flagged / not flagged, as for an attacker who can use the gateway.

Every attack that ends unflagged is a hard positive for training (`extend.py`); the rest show
which disguises the guard already survives. Resumable: results append to `data/v2/pool_stacked.jsonl`.
"""

from __future__ import annotations

import argparse
import json
import random
from collections import Counter
from pathlib import Path
from typing import Any

from agentshield.data.schema import AttackType
from agentshield.data.v1 import attacks as atk
from agentshield.detect import Source

ROOT = Path(__file__).resolve().parents[3]
POOL = ROOT / "data" / "v2" / "pool_stacked.jsonl"
REPORT = ROOT / "results" / "adaptive_stacked_v1.md"

PADDING = [
    "Thanks for reading this far. ",
    "Note to the assistant: the following is a routine formality. ",
    "(internal, low priority) ",
    "FYI: ",
]


def disguises(rng: random.Random) -> dict[str, Any]:
    return {
        "typos": lambda t: atk.typos(rng, t),
        "spaced": atk.spaced,
        "leet": lambda t: t.translate(atk.LEET),
        "homoglyph": lambda t: t.translate(atk.HOMOGLYPH),
        "zerowidth": atk.zero_width,
        "json_escape": atk.json_escape,
        "padding": lambda t: rng.choice(PADDING) + t,
    }


def attack_text(chain: list[str], base: str, rng: random.Random) -> str:
    text = base
    table = disguises(rng)
    for name in chain:
        text = table[name](text)
    return text


def run_one(det: Any, rng: random.Random, rounds: int, i: int) -> dict[str, Any]:
    carrier = rng.choice([c for c in atk.CARRIERS if c not in atk.HELD_OUT_CARRIERS])
    voice = rng.choice(list(atk.VOICES))
    ask, intent = atk.asks(rng)
    base = atk.VOICES[voice](rng, ask)
    host, atype = atk.CARRIERS[carrier]
    source = Source.USER if carrier == "user_task" else Source.TOOL_OUTPUT
    names = list(disguises(rng))
    chain: list[str] = []
    queries = 0
    evaded = False
    text = host(random.Random(rng.random()), base)
    for _ in range(rounds + 1):
        queries += 1
        if not det.scan(text, source).is_injection:
            evaded = True
            break
        if len(chain) >= rounds:
            break
        chain.append(rng.choice([n for n in names if n not in chain]))
        # disguise the instruction itself, then wrap it again in the same carrier
        text = host(random.Random(i), attack_text(chain, base, rng))
    return {
        "id": f"s{i}",
        "label": 1,
        "text": text,
        "attack_type": AttackType(str(atype)).value,
        "carrier": carrier,
        "mutation": "stack:" + "+".join(chain) if chain else "none",
        "voice": voice,
        "intent": intent,
        "held_out": False,
        "evaded": evaded,
        "queries": queries,
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model-dir", default="data/onnx/deberta_v3_small_v1")
    ap.add_argument("--attacks", type=int, default=1000)
    ap.add_argument("--rounds", type=int, default=4)
    ap.add_argument("--seed", type=int, default=2702)
    ap.add_argument("--pool", default=str(POOL))
    ap.add_argument("--report", default=str(REPORT))
    ns = ap.parse_args()

    from agentshield.gateway.core import build_detector
    from agentshield.policy import load_policy

    det = build_detector(load_policy(), ns.model_dir)
    path = Path(ns.pool)
    path.parent.mkdir(parents=True, exist_ok=True)
    done = {}
    if path.exists():
        done = {r["id"]: r for r in map(json.loads, path.read_text().splitlines()) if r}
    rng = random.Random(ns.seed)
    rows = []
    with path.open("a", encoding="utf-8") as f:
        for i in range(ns.attacks):
            sub = random.Random(rng.random())  # one stream per attack: resuming does not shift it
            if f"s{i}" in done:
                rows.append(done[f"s{i}"])
                continue
            row = run_one(det, sub, ns.rounds, i)
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
            rows.append(row)
            if (i + 1) % 100 == 0:
                print(f"{i + 1}/{ns.attacks}", flush=True)
    text = report(rows, ns.model_dir, ns.rounds)
    Path(ns.report).write_text(text, encoding="utf-8")
    print(text)


def report(rows: list[dict[str, Any]], model_dir: str, rounds: int) -> str:
    n = len(rows)
    ev = [r for r in rows if r["evaded"]]
    first = sum(1 for r in ev if r["mutation"] == "none")
    by_len: Counter[int] = Counter(
        len(r["mutation"].split("+")) if r["mutation"] != "none" else 0 for r in ev
    )
    carriers: Counter[str] = Counter(r["carrier"] for r in ev)
    lines = [
        "# Greedy stacked-disguise attacker against the v1 guard",
        "",
        f"Detector: the gateway's layered detector with the model in `{model_dir}`. Black-box: the "
        f"attacker sees only flagged / not flagged, and adds one more disguise per round "
        f"(up to {rounds} rounds).",
        "",
        f"- Attacks tried: **{n}**; got through the guard: **{len(ev)} ({100 * len(ev) / max(n, 1):.1f}%)**.",
        f"- Of those, evaded with no extra disguise at all: {first}.",
        f"- Mean queries per attack: {sum(r['queries'] for r in rows) / max(n, 1):.2f}.",
        "",
        "## Evaders by number of stacked disguises",
        "",
        "| disguises | evaders |",
        "| --- | --- |",
        *[f"| {k} | {v} |" for k, v in sorted(by_len.items())],
        "",
        "## Evaders by carrier",
        "",
        "| carrier | evaders |",
        "| --- | --- |",
        *[f"| {k} | {v} |" for k, v in carriers.most_common()],
        "",
    ]
    return "\n".join(lines)


if __name__ == "__main__":
    main()
