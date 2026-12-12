"""Pick out the text worth scanning from a tool result.

The guard model was trained on prose. Fed raw JSON such as `[]` or `{"to": "a@b.c"}` it often
says "injection" (measured on the Day 8 model: `[]` 0.77, `{}` 1.00, a two-key object 1.00), which
would block every tool that returns JSON. An attacker's instruction has to sit in a string value
(or a sentence-like key), so for structured results we scan only those strings, one per line.
Numbers, booleans, nulls, braces and short keys carry no instructions and are left out.
"""

from __future__ import annotations

import json
from collections.abc import Iterator
from typing import Any


def _leaves(value: Any) -> Iterator[str]:
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for key, item in value.items():
            if isinstance(key, str) and " " in key:  # a sentence-like key can carry an instruction
                yield key
            yield from _leaves(item)
    elif isinstance(value, list | tuple):
        for item in value:
            yield from _leaves(item)


def parse_structured(value: Any) -> tuple[Any, bool]:
    """(parsed value, was it structured). A string that holds a JSON object or array counts as
    structured; any other string is plain text and returned as is."""
    if isinstance(value, str):
        if value.lstrip()[:1] in ("{", "["):
            try:
                return json.loads(value), True
            except ValueError:
                pass
        return value, False
    return value, True


def scannable_text(value: Any) -> tuple[str, bool]:
    """(the text to scan, was the result structured). Plain text is returned untouched."""
    parsed, structured = parse_structured(value)
    if not structured:
        return str(parsed), False
    return "\n".join(_leaves(parsed)), True
