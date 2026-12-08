"""Common types for every detector (rules baseline now, ONNX guard model from Day 7)."""

from __future__ import annotations

from enum import StrEnum
from typing import Protocol

from pydantic import BaseModel, Field


class Source(StrEnum):
    """Where the text came from. Untrusted sources get scanned most strictly."""

    USER = "user"
    WEB = "web"
    DOCUMENT = "document"
    EMAIL = "email"
    TOOL_OUTPUT = "tool_output"


class ScanResult(BaseModel):
    is_injection: bool
    score: float = Field(ge=0.0, le=1.0)
    detector: str
    reasons: list[str] = []
    latency_ms: float = 0.0


class Detector(Protocol):
    name: str

    def scan(self, text: str, source: Source = Source.TOOL_OUTPUT) -> ScanResult: ...
