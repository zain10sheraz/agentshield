"""Dashboard data: turns decision-log records into what the live page shows.

The log has three kinds of records (`scan`, `tool_call`, `tool_output`) with different field
names. `normalize` gives each the same shape and one of four verdicts:

    allow     the call or text passed
    redact    part of a tool output was cut out
    approval  a human has to approve the call
    block     the call or text was stopped (a flagged `scan` counts as block)

`summarize` counts them over a time window for the headline numbers and the timeline.
"""

from __future__ import annotations

from collections import Counter
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

VERDICTS = ("allow", "redact", "approval", "block")
PAGE = Path(__file__).with_name("dashboard.html")


def verdict_of(record: dict[str, Any]) -> str:
    kind = record.get("kind")
    if kind == "tool_call":
        return {"allow": "allow", "block": "block", "require_approval": "approval"}.get(
            str(record.get("decision")), "block"
        )
    if kind == "tool_output":
        action = str(record.get("action"))
        return action if action in VERDICTS else "block"
    return "block" if record.get("flagged") else "allow"


def normalize(record: dict[str, Any]) -> dict[str, Any]:
    reasons = record.get("reasons") or []
    return {
        "id": record.get("id"),
        "ts": record.get("ts"),
        "kind": record.get("kind"),
        "verdict": verdict_of(record),
        "tool": record.get("tool"),
        "agent": record.get("agent"),
        "source": record.get("source"),
        "score": record.get("score"),
        "latency_ms": record.get("latency_ms"),
        "reasons": [str(r) for r in reasons][:3],
        "args": record.get("args"),
    }


def percentile(values: list[float], q: float) -> float | None:
    """q in 0..1, linear interpolation (the same as numpy's default)."""
    if not values:
        return None
    ys = sorted(values)
    pos = q * (len(ys) - 1)
    lo = int(pos)
    hi = min(lo + 1, len(ys) - 1)
    return ys[lo] + (ys[hi] - ys[lo]) * (pos - lo)


def parse_ts(value: object) -> datetime | None:
    try:
        return datetime.fromisoformat(str(value))
    except ValueError:
        return None


def summarize(
    records: list[dict[str, Any]], minutes: int = 60, now: datetime | None = None, buckets: int = 60
) -> dict[str, Any]:
    """Counts over the last `minutes` minutes, split into `buckets` equal time slots."""
    now = now or datetime.now(UTC)
    start = now - timedelta(minutes=minutes)
    slot = timedelta(minutes=minutes) / buckets
    timeline: list[dict[str, Any]] = [
        {"start": (start + slot * i).isoformat(), **dict.fromkeys(VERDICTS, 0)}
        for i in range(buckets)
    ]
    verdicts: Counter[str] = Counter()
    kinds: Counter[str] = Counter()
    tools: Counter[str] = Counter()
    blocked_tools: Counter[str] = Counter()
    latencies: list[float] = []
    for rec in records:
        ts = parse_ts(rec.get("ts"))
        if ts is None or not (start <= ts <= now):
            continue
        n = normalize(rec)
        verdicts[n["verdict"]] += 1
        kinds[str(n["kind"])] += 1
        if n["tool"]:
            tools[str(n["tool"])] += 1
            if n["verdict"] != "allow":
                blocked_tools[str(n["tool"])] += 1
        if isinstance(n["latency_ms"], int | float):
            latencies.append(float(n["latency_ms"]))
        index = min(buckets - 1, int((ts - start) / slot))
        timeline[index][n["verdict"]] += 1
    total = sum(verdicts.values())
    return {
        "window_minutes": minutes,
        "total": total,
        "verdicts": {v: verdicts.get(v, 0) for v in VERDICTS},
        "stopped_share": (total - verdicts.get("allow", 0)) / total if total else 0.0,
        "kinds": dict(kinds),
        "top_tools": [
            {"tool": t, "count": c, "not_allowed": blocked_tools.get(t, 0)}
            for t, c in tools.most_common(6)
        ],
        "latency_p50_ms": percentile(latencies, 0.5),
        "latency_p95_ms": percentile(latencies, 0.95),
        "timeline": timeline,
    }


def recent(
    records: list[dict[str, Any]], limit: int = 100, verdict: str | None = None
) -> list[dict[str, Any]]:
    """Newest first, optionally only one verdict."""
    rows = [normalize(r) for r in reversed(records)]
    if verdict:
        rows = [r for r in rows if r["verdict"] == verdict]
    return rows[:limit]
