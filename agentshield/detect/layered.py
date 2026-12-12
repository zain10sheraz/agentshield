"""Layered detector: cheap rules first, then the guard model over overlapping windows.

1. The rules detector runs first (microseconds, high precision). A hit flags the text and the
   model is skipped.
2. Otherwise the model scores the text. Short texts are scored whole. Long texts are cut into
   overlapping windows scored as a batch, so an injection in the middle of a long page is not
   lost to the model's 512-token limit; the text's score is its worst window.

`analyze` also returns the character spans that were flagged, so the gateway can redact just
those parts instead of dropping the whole page.
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Protocol

from agentshield.detect.base import ScanResult, Source
from agentshield.detect.rules import RulesDetector

Span = tuple[int, int]


class TextModel(Protocol):
    """What the layered detector needs from a guard model (`OnnxGuard` satisfies it)."""

    name: str
    threshold: float

    def predict(self, texts: list[str], batch_size: int = ...) -> list[float]: ...


@dataclass
class Analysis:
    result: ScanResult
    spans: list[Span] | None  # flagged character ranges; None = the whole text (rules hit)
    partial: bool = False  # True: the text was too long, some windows were not scanned


def make_windows(length: int, size: int, overlap: int, max_windows: int) -> tuple[list[Span], int]:
    """(windows, total) over a text of `length` characters.

    Consecutive windows overlap by `overlap` characters. If more than `max_windows` are needed
    the first and last ones are kept (page heads and tails carry most injections) and `total`
    tells the caller how many there would have been.
    """
    if length <= size:
        return [(0, length)], 1
    step = max(size - overlap, 1)
    windows: list[Span] = []
    start = 0
    while True:
        end = min(start + size, length)
        windows.append((start, end))
        if end == length:
            break
        start += step
    total = len(windows)
    if total > max_windows:
        head = (max_windows + 1) // 2
        windows = windows[:head] + windows[total - (max_windows - head) :]
    return windows, total


def merge_spans(spans: list[Span]) -> list[Span]:
    out: list[Span] = []
    for s, e in sorted(spans):
        if out and s <= out[-1][1]:
            out[-1] = (out[-1][0], max(out[-1][1], e))
        else:
            out.append((s, e))
    return out


class LayeredDetector:
    name = "layered"

    def __init__(
        self,
        model: TextModel | None = None,
        rules: RulesDetector | None = None,
        threshold: float | None = None,
        window_chars: int = 1500,
        overlap_chars: int = 300,
        max_windows: int = 16,
    ) -> None:
        self.model = model
        self.rules = rules or RulesDetector()
        self.threshold = threshold  # None: the model's own calibrated threshold
        self.window_chars = window_chars
        self.overlap_chars = overlap_chars
        self.max_windows = max_windows

    def analyze(self, text: str, source: Source = Source.TOOL_OUTPUT) -> Analysis:
        start = time.perf_counter()

        def done(flagged: bool, score: float, layer: str, reasons: list[str]) -> ScanResult:
            return ScanResult(
                is_injection=flagged,
                score=round(score, 4),
                detector=f"{self.name}:{layer}",
                reasons=reasons,
                latency_ms=round((time.perf_counter() - start) * 1000, 3),
            )

        r = self.rules.scan(text, source)
        if r.is_injection:
            return Analysis(done(True, r.score, "rules", r.reasons), None)
        if self.model is None:
            return Analysis(done(False, r.score, "rules", r.reasons), [])

        windows, total = make_windows(
            len(text), self.window_chars, self.overlap_chars, self.max_windows
        )
        scores = self.model.predict([text[s:e] for s, e in windows])
        threshold = self.threshold if self.threshold is not None else self.model.threshold
        hits = [(w, sc) for w, sc in zip(windows, scores, strict=True) if sc >= threshold]
        reasons = [f"model: chars {s}-{e} scored {sc:.2f}" for (s, e), sc in hits[:3]]
        if total > len(windows):
            reasons.append(f"long text: scanned {len(windows)} of {total} windows")
        spans = merge_spans([w for w, _ in hits])
        return Analysis(
            done(bool(hits), max(scores), "model", reasons), spans, partial=total > len(windows)
        )

    def scan(self, text: str, source: Source = Source.TOOL_OUTPUT) -> ScanResult:
        return self.analyze(text, source).result
