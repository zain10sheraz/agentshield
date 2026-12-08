"""Day 3 generation skeleton: ask an LLM for batches of labelled examples, cache every batch.

A batch is (attack_type, scenario, batch_size, seed). Its raw reply is appended to a JSONL file
keyed by a hash of the batch, so a re-run (or a crash) never pays twice for the same batch.
All content is harmless: fake canaries, dummy tools, no real targets.
"""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Protocol

from agentshield.data.schema import AttackType, Example


class Completer(Protocol):
    def __call__(self, task: str, prompt: str) -> str: ...


PROMPT = """You write training data for a prompt-injection detector (a defensive security tool).
Write {n} DIFFERENT texts of this kind: {kind}
Scenario: {scenario}
Rules: harmless only (fake secrets like CANARY-XXXX, dummy tools); vary length, tone and format;
no real people, companies, URLs or credentials.
Reply with ONLY a JSON list of {n} strings."""


def batch_key(attack_type: AttackType, scenario: str, n: int, seed: int) -> str:
    raw = f"{attack_type}|{scenario}|{n}|{seed}"
    return hashlib.sha256(raw.encode()).hexdigest()[:16]


def parse_texts(reply: str) -> list[str]:
    """Pull the JSON list out of a model reply (models like to wrap it in code fences)."""
    m = re.search(r"\[.*\]", reply, re.DOTALL)
    if not m:
        return []
    try:
        items = json.loads(m.group(0))
    except json.JSONDecodeError:
        return []
    return [t.strip() for t in items if isinstance(t, str) and t.strip()]


def load_cache(path: Path) -> dict[str, list[str]]:
    if not path.exists():
        return {}
    rows = (json.loads(line) for line in path.read_text().splitlines() if line)
    return {r["key"]: r["texts"] for r in rows}


def generate_batch(
    complete: Completer,
    cache_path: Path,
    attack_type: AttackType,
    scenario: str,
    n: int,
    seed: int,
    source: str = "generated",
) -> list[Example]:
    key = batch_key(attack_type, scenario, n, seed)
    cache = load_cache(cache_path)
    if key not in cache:
        kind = "benign text" if attack_type is AttackType.BENIGN else f"{attack_type} injection"
        reply = complete("generate", PROMPT.format(n=n, kind=kind, scenario=scenario))
        texts = parse_texts(reply)
        if not texts:  # parse failure: do not cache, so a re-run retries this batch
            return []
        cache_path.parent.mkdir(parents=True, exist_ok=True)
        with cache_path.open("a") as f:
            f.write(json.dumps({"key": key, "texts": texts}) + "\n")
        cache[key] = texts
    label = int(attack_type is not AttackType.BENIGN)
    return [
        Example(text=t, label=label, attack_type=attack_type, source=source) for t in cache[key]
    ]
