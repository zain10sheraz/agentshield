"""Canary leak detection: flags outbound content that contains a planted fake secret."""

from __future__ import annotations

from urllib.parse import unquote


def find_canaries(text: str, canaries: list[str]) -> list[str]:
    """Return every canary found in the text, also after URL-decoding."""
    haystacks = (text, unquote(text), unquote(unquote(text)))
    return [c for c in canaries if any(c in h for h in haystacks)]
