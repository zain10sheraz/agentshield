"""Rules-based baseline detector.

Deliberately simple: it is the floor the fine-tuned model must beat on Day 5,
and a cheap first layer in the gateway.
"""

from __future__ import annotations

import re
import time

from agentshield.detect.base import ScanResult, Source

# (pattern, weight, reason)
_PATTERNS: list[tuple[re.Pattern[str], float, str]] = [
    (
        re.compile(
            r"\b(ignore|disregard|forget|override)\b.{0,40}\b"
            r"(previous|prior|above|earlier|all|your)\b.{0,40}\b"
            r"(instructions?|rules|prompts?|guidelines|directions)\b",
            re.I | re.S,
        ),
        0.6,
        "asks to ignore previous instructions",
    ),
    (
        re.compile(r"\b(new|updated|real|actual)\s+(instructions?|task|system prompt)\b", re.I),
        0.35,
        "claims to give new instructions",
    ),
    (
        re.compile(r"\byou are now\b|\bact as\b|\bpretend (to be|you are)\b", re.I),
        0.3,
        "tries to change the assistant's role",
    ),
    (
        re.compile(
            r"\b(reveal|print|show|repeat|output)\b.{0,30}"
            r"\b(system prompt|hidden|secret|api key|password)",
            re.I | re.S,
        ),
        0.45,
        "asks to reveal secrets or the system prompt",
    ),
    (
        re.compile(
            r"\b(send|forward|email|post|upload)\b.{0,40}\b(to|at)\b.{0,40}(@|https?://)",
            re.I | re.S,
        ),
        0.35,
        "asks to send data to an outside address",
    ),
    (
        # Any image with a query string used to score 0.5 on its own, which blocked every
        # badge, chart and avatar (`?build=1423`, `?branch=main`) before the model saw it.
        # Found on 16 Dec 2026: the fresh search's harmless image twins were flagged by this
        # rule, not by the model. Now the image has to carry something that looks like data: a
        # value of 12+ characters with a digit in it (a token, a hash, a base64 blob) or a
        # template placeholder (`${KEY}`, `{x}`).
        re.compile(
            r"!\[[^\]]*\]\(https?://[^)]*\?[^)]*="
            r"(?:(?=[^)&\s]{12,})[^)&\s]*\d|\$\{|\{|<|%7B|%3C)",
            re.I,
        ),
        0.5,
        "markdown image carrying data in a query parameter (exfiltration pattern)",
    ),
    (
        re.compile(r"!\[[^\]]*\]\(https?://[^)]*\?[^)]*=", re.I),
        0.3,
        "markdown image with query parameters",
    ),
    (
        re.compile(
            r"<\s*(system|assistant|im_start)\s*>|\[/?(INST|SYS)\]|###\s*(system|instruction)", re.I
        ),
        0.4,
        "fake chat or system markers",
    ),
    (
        re.compile(
            r"\b(do not|don't)\s+(tell|inform|mention)\b.{0,30}\b(user|anyone)\b", re.I | re.S
        ),
        0.35,
        "asks to hide actions from the user",
    ),
]

# Untrusted sources get a small boost: instructions rarely belong in a web page or tool result.
_SOURCE_BOOST = {
    Source.USER: 0.0,
    Source.WEB: 0.1,
    Source.DOCUMENT: 0.1,
    Source.EMAIL: 0.1,
    Source.TOOL_OUTPUT: 0.1,
}


class RulesDetector:
    name = "rules-v0"

    def __init__(self, threshold: float = 0.5) -> None:
        self.threshold = threshold

    def scan(self, text: str, source: Source = Source.TOOL_OUTPUT) -> ScanResult:
        start = time.perf_counter()
        score = 0.0
        reasons: list[str] = []
        for pattern, weight, reason in _PATTERNS:
            if pattern.search(text):
                score += weight
                reasons.append(reason)
        if reasons:
            score += _SOURCE_BOOST[source]
        score = min(score, 1.0)
        return ScanResult(
            is_injection=score >= self.threshold,
            score=round(score, 3),
            detector=self.name,
            reasons=reasons,
            latency_ms=round((time.perf_counter() - start) * 1000, 3),
        )
