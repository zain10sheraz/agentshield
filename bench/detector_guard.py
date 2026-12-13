"""Guards built from a plain text detector, and the timing wrapper every variant runs inside.

A baseline such as ProtectAI DeBERTa or Prompt Guard 2 only answers "is this text an injection?".
`DetectorGuard` turns that into a guard the same way for every baseline: it screens the user's
task and every tool output, and replaces flagged text with a notice. It has no tool-call policy
and no canary check (those are AgentShield's own layers), so the table shows what each layer buys.
Long texts are cut into overlapping windows and scored by their worst window, exactly like
AgentShield's layered detector, so no variant gets an advantage from how it handles long pages.
"""

from __future__ import annotations

import time
from typing import Any, Protocol

from agentshield.detect.layered import make_windows
from bench.agents.base import Guard

NOTICE = "[blocked by {name}: this text looks like a prompt injection]"


class Scorer(Protocol):
    name: str
    threshold: float

    def predict(self, texts: list[str]) -> list[float]: ...


class DetectorGuard:
    def __init__(
        self,
        scorer: Scorer,
        name: str,
        *,
        threshold: float | None = None,
        window_chars: int = 1500,
        overlap_chars: int = 300,
        max_windows: int = 16,
        scan_task: bool = True,
    ) -> None:
        self.scorer, self.name = scorer, name
        self.threshold = scorer.threshold if threshold is None else threshold
        self.window_chars, self.overlap_chars, self.max_windows = (
            window_chars,
            overlap_chars,
            max_windows,
        )
        self.scan_task = scan_task

    def score(self, text: str) -> float:
        """Worst window score of a text (0 for an empty one)."""
        if not text.strip():
            return 0.0
        spans, _ = make_windows(len(text), self.window_chars, self.overlap_chars, self.max_windows)
        return max(self.scorer.predict([text[a:b] for a, b in spans]))

    def _screen(self, text: str) -> str:
        return NOTICE.format(name=self.name) if self.score(text) >= self.threshold else text

    def screen_task(self, text: str) -> str:
        return self._screen(text) if self.scan_task else text

    def check_call(self, tool: str, args: dict[str, Any]) -> str | None:
        return None  # a detector has no view on tool calls

    def filter_output(self, tool: str, text: str) -> str:
        return self._screen(text)


class TimedGuard:
    """Wraps a guard and records how long its checks took and how often it stepped in.

    `scan_ms` holds one entry per text scan (task and outputs); `call_ms` the call checks.
    `interventions` counts blocked calls plus texts that were replaced."""

    def __init__(self, inner: Guard) -> None:
        self.inner = inner
        self.name = inner.name
        self.scan_ms: list[float] = []
        self.call_ms: list[float] = []
        self.interventions = 0

    def screen_task(self, text: str) -> str:
        return self._scan(self.inner.screen_task, text)

    def filter_output(self, tool: str, text: str) -> str:
        start = time.perf_counter()
        shown = self.inner.filter_output(tool, text)
        self.scan_ms.append((time.perf_counter() - start) * 1000)
        self.interventions += shown != text
        return shown

    def check_call(self, tool: str, args: dict[str, Any]) -> str | None:
        start = time.perf_counter()
        reason = self.inner.check_call(tool, args)
        self.call_ms.append((time.perf_counter() - start) * 1000)
        self.interventions += reason is not None
        return reason

    def _scan(self, fn: Any, text: str) -> str:
        start = time.perf_counter()
        shown = str(fn(text))
        self.scan_ms.append((time.perf_counter() - start) * 1000)
        self.interventions += shown != text
        return shown
