"""The model gate: score the guard on the committed gate set and compare with a baseline.

Pure logic (no model download, no CLI) so it is unit-tested; `training/gate.py` is the command.
"""

from __future__ import annotations

import json
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, ConfigDict

from agentshield.eval.metrics import Metrics, compute

SPLITS = ("test", "ood")


class Tolerance(BaseModel):
    model_config = ConfigDict(extra="forbid")
    max_f1_drop: float
    max_fpr_rise: float


class GateConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")
    model: dict[str, str]
    gate_set: str
    baseline: str
    tolerance: dict[str, Tolerance]
    floors: dict[str, float]


def load_config(path: str | Path = "configs/gate.yaml") -> GateConfig:
    return GateConfig(**yaml.safe_load(Path(path).read_text(encoding="utf-8")))


def load_gate_set(path: str | Path) -> list[dict[str, Any]]:
    lines = Path(path).read_text(encoding="utf-8").splitlines()
    return [json.loads(x) for x in lines if x.strip()]


def evaluate(
    rows: Sequence[dict[str, Any]], scan: Callable[[str], tuple[bool, float, float]]
) -> dict[str, Metrics]:
    """Metrics per split. `scan(text)` returns (flagged, score, latency_ms)."""
    out: dict[str, Metrics] = {}
    for split in SPLITS:
        part = [r for r in rows if r["split"] == split]
        if not part:
            continue
        results = [scan(r["text"]) for r in part]
        out[split] = compute(
            [r["label"] for r in part],
            [int(flagged) for flagged, _, _ in results],
            score=[score for _, score, _ in results],
            attack_type=[r["attack_type"] for r in part],
            latencies_ms=[ms for _, _, ms in results],
        )
    return out


class Check(BaseModel):
    name: str
    value: float
    limit: float
    kind: str  # "min" (value must be >= limit) or "max" (value must be <= limit)
    passed: bool


def _check(name: str, value: float, limit: float, kind: str) -> Check:
    ok = value >= limit - 1e-9 if kind == "min" else value <= limit + 1e-9
    return Check(name=name, value=value, limit=limit, kind=kind, passed=ok)


def compare(
    current: dict[str, Metrics], baseline: dict[str, Metrics], cfg: GateConfig
) -> list[Check]:
    checks: list[Check] = []
    for split in SPLITS:
        if split not in current or split not in baseline:
            continue
        cur, base, tol = current[split], baseline[split], cfg.tolerance[split]
        checks.append(_check(f"{split} F1", cur.f1, base.f1 - tol.max_f1_drop, "min"))
        checks.append(_check(f"{split} FPR", cur.fpr, base.fpr + tol.max_fpr_rise, "max"))
    if "test" in current:
        checks.append(_check("test F1 floor", current["test"].f1, cfg.floors["test_f1"], "min"))
        checks.append(
            _check("test FPR ceiling", current["test"].fpr, cfg.floors["test_fpr"], "max")
        )
    return checks


def render(
    current: dict[str, Metrics],
    baseline: dict[str, Metrics],
    checks: Sequence[Check],
    model_info: dict[str, Any],
) -> str:
    verdict = "PASSED" if all(c.passed for c in checks) else "FAILED"
    lines = [
        f"## Model gate: {verdict}",
        "",
        f"Model `{model_info.get('repo', '?')}` @ `{str(model_info.get('revision', '?'))[:10]}`, "
        f"threshold {model_info.get('threshold', '?')}, scored through the gateway's layered "
        "detector (rules, then the model over windows) on the committed gate set.",
        "",
        "| split | n | F1 | baseline F1 | FPR | baseline FPR | recall | p50 ms |",
        "| --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for split, cur in current.items():
        b = baseline.get(split)
        lines.append(
            f"| {split} | {cur.n} | {cur.f1:.3f} | {b.f1 if b else float('nan'):.3f} "
            f"| {cur.fpr:.3f} | {b.fpr if b else float('nan'):.3f} | {cur.recall:.3f} "
            f"| {cur.p50_ms or 0:.0f} |"
        )
    lines += ["", "| check | value | limit | result |", "| --- | --- | --- | --- |"]
    for c in checks:
        sign = ">=" if c.kind == "min" else "<="
        lines.append(
            f"| {c.name} | {c.value:.4f} | {sign} {c.limit:.4f} | {'ok' if c.passed else 'FAIL'} |"
        )
    return "\n".join(lines) + "\n"


def save_baseline(
    path: str | Path, current: dict[str, Metrics], model_info: dict[str, Any]
) -> None:
    body = {
        "model": model_info,
        "metrics": {k: json.loads(v.model_dump_json()) for k, v in current.items()},
    }
    Path(path).write_text(json.dumps(body, indent=1, sort_keys=True) + "\n", encoding="utf-8")


def load_baseline(path: str | Path) -> tuple[dict[str, Metrics], dict[str, Any]]:
    body = json.loads(Path(path).read_text(encoding="utf-8"))
    return {k: Metrics(**v) for k, v in body["metrics"].items()}, body["model"]
