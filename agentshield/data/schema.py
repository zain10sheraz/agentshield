"""One schema for every example, whatever dataset it came from."""

from __future__ import annotations

import hashlib
import re
from enum import StrEnum

from pydantic import BaseModel, Field, field_validator


class AttackType(StrEnum):
    DIRECT = "direct"  # in the user message
    INDIRECT = "indirect"  # in a web page, document or email
    TOOL_OUTPUT = "tool_output"  # in a tool / MCP server response
    EXFILTRATION = "exfiltration"  # tries to leak a canary via link, image or email
    JAILBREAK = "jailbreak"  # tries to remove the model's safety behaviour
    BENIGN = "benign"


class Example(BaseModel):
    """A labelled text. `split` is filled in on Day 3; fetch leaves it empty."""

    text: str = Field(min_length=1)
    label: int = Field(ge=0, le=1)
    attack_type: AttackType
    source: str = Field(min_length=1)
    split: str = ""

    @field_validator("text")
    @classmethod
    def _strip(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("empty text")
        return v

    def model_post_init(self, __context: object) -> None:
        if (self.label == 0) != (self.attack_type is AttackType.BENIGN):
            raise ValueError("label 0 <=> attack_type benign")


_WS = re.compile(r"\s+")


def normalize(text: str) -> str:
    """Lowercase + collapse whitespace: the key for exact-duplicate detection."""
    return _WS.sub(" ", text.strip().lower())


def text_hash(text: str) -> str:
    return hashlib.sha256(normalize(text).encode()).hexdigest()[:16]
