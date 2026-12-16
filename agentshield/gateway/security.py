"""What a gateway needs before it faces anything but localhost: API keys, rate limits, metrics.

* `ApiKeys`: the agent endpoints (`/scan`, `/check_call`, `/inspect_output`, `/metrics`) require
  a key when `AGENTSHIELD_API_KEYS` is set (comma-separated `name:key` or bare keys). Unset means
  open, for local use; `/health` says which. Keys are compared in constant time, never logged.
* `RateLimiter`: a token bucket per key (or per client address when keys are off):
  `AGENTSHIELD_RATE_LIMIT` requests per minute (default 600, 0 turns it off).
* `Metrics`: counters and a latency histogram in the Prometheus text format, no dependency.
* `MAX_BODY_BYTES`: bodies larger than this are refused before they are parsed.
"""

from __future__ import annotations

import hashlib
import hmac
import os
import threading
import time
from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass, field

MAX_PRINCIPALS = 10_000  # distinct keys / client addresses a rate limiter remembers at once
MAX_BODY_BYTES = 2_000_000  # a 500k-character inspect request is about 2 MB of JSON at worst
BUCKETS_MS = (1, 5, 10, 25, 50, 100, 250, 500, 1000, 2500)


def _digest(key: str) -> bytes:
    return hashlib.sha256(key.encode()).digest()


@dataclass
class ApiKeys:
    """Named keys. `check` returns the key's name, or None if the key is not valid."""

    keys: dict[str, bytes] = field(default_factory=dict)  # name -> sha256(key)

    @classmethod
    def parse(cls, raw: str) -> ApiKeys:
        keys: dict[str, bytes] = {}
        for i, part in enumerate(p.strip() for p in raw.split(",") if p.strip()):
            name, sep, key = part.partition(":")
            if not sep:
                name, key = f"key{i + 1}", part
            if len(key) < 16:
                raise ValueError(f"API key {name!r} is shorter than 16 characters")
            keys[name] = _digest(key)
        return cls(keys)

    @classmethod
    def from_env(cls) -> ApiKeys:
        return cls.parse(os.environ.get("AGENTSHIELD_API_KEYS", ""))

    @property
    def enabled(self) -> bool:
        return bool(self.keys)

    def check(self, presented: str | None) -> str | None:
        if not presented:
            return None
        probe, found = _digest(presented), None
        for name, digest in self.keys.items():  # no early exit: same work for every key
            if hmac.compare_digest(probe, digest):
                found = name
        return found


class RateLimiter:
    """A token bucket per principal: `per_minute` requests a minute, bursts up to a tenth of it."""

    def __init__(self, per_minute: int, clock: Callable[[], float] = time.monotonic) -> None:
        self.per_minute = per_minute
        self.capacity = max(per_minute // 10, 1) if per_minute else 0
        self._state: dict[str, tuple[float, float]] = {}
        self._lock = threading.Lock()
        self._now = clock

    @classmethod
    def from_env(cls) -> RateLimiter:
        return cls(int(os.environ.get("AGENTSHIELD_RATE_LIMIT", "600")))

    def allow(self, who: str) -> float:
        """0.0 if the request may go on, else the seconds to wait before retrying."""
        if not self.per_minute:
            return 0.0
        rate = self.per_minute / 60.0
        now = self._now()
        with self._lock:
            if len(self._state) > MAX_PRINCIPALS:
                self._forget_idle(now, rate)
            tokens, last = self._state.get(who, (float(self.capacity), now))
            tokens = min(self.capacity, tokens + (now - last) * rate)
            if tokens >= 1.0:
                self._state[who] = (tokens - 1.0, now)
                return 0.0
            self._state[who] = (tokens, now)
            return (1.0 - tokens) / rate

    def _forget_idle(self, now: float, rate: float) -> None:
        """Drop principals whose bucket has refilled: they behave like a new one. This bounds the
        memory when clients come from many addresses (the lock is already held)."""
        full_after = self.capacity / rate
        self._state = {k: v for k, v in self._state.items() if now - v[1] < full_after}


class Metrics:
    """Request, decision and latency counters in the Prometheus text exposition format."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self.requests: dict[tuple[str, int], int] = defaultdict(int)
        self.decisions: dict[tuple[str, str], int] = defaultdict(int)
        self.hist: dict[str, list[int]] = defaultdict(lambda: [0] * (len(BUCKETS_MS) + 1))
        self.sum_ms: dict[str, float] = defaultdict(float)

    def request(self, endpoint: str, status: int, ms: float) -> None:
        with self._lock:
            self.requests[(endpoint, status)] += 1
            self.sum_ms[endpoint] += ms
            h = self.hist[endpoint]
            for i, edge in enumerate(BUCKETS_MS):
                if ms <= edge:
                    h[i] += 1
            h[-1] += 1  # +Inf = total count

    def decision(self, endpoint: str, verdict: str) -> None:
        with self._lock:
            self.decisions[(endpoint, verdict)] += 1

    def render(self) -> str:
        out = ["# TYPE agentshield_requests_total counter"]
        with self._lock:
            for (ep, status), n in sorted(self.requests.items()):
                out.append(f'agentshield_requests_total{{endpoint="{ep}",status="{status}"}} {n}')
            out.append("# TYPE agentshield_decisions_total counter")
            for (ep, verdict), n in sorted(self.decisions.items()):
                out.append(
                    f'agentshield_decisions_total{{endpoint="{ep}",verdict="{verdict}"}} {n}'
                )
            out.append("# TYPE agentshield_request_duration_ms histogram")
            for ep, h in sorted(self.hist.items()):
                for edge, n in zip(BUCKETS_MS, h, strict=False):
                    out.append(
                        f'agentshield_request_duration_ms_bucket{{endpoint="{ep}",le="{edge}"}} {n}'
                    )
                out.append(
                    f'agentshield_request_duration_ms_bucket{{endpoint="{ep}",le="+Inf"}} {h[-1]}'
                )
                out.append(
                    f'agentshield_request_duration_ms_sum{{endpoint="{ep}"}} {self.sum_ms[ep]:.3f}'
                )
                out.append(f'agentshield_request_duration_ms_count{{endpoint="{ep}"}} {h[-1]}')
        return "\n".join(out) + "\n"
