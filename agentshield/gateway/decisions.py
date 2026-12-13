"""Decision log: one JSON line per gateway decision (the dashboard and the bench read it).

Privacy rule: the log never stores the raw text or tool arguments. It stores a short hash, the
length and a truncated preview of argument values with canaries replaced, which is enough to
audit a decision without copying secrets or page contents into a second place.
"""

from __future__ import annotations

import hashlib
import json
import threading
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from agentshield.policy.engine import walk_strings

PREVIEW_CHARS = 60


def text_fingerprint(text: str) -> dict[str, Any]:
    return {"sha256": hashlib.sha256(text.encode()).hexdigest()[:16], "chars": len(text)}


def summarize_args(args: dict[str, Any], canaries: list[str]) -> dict[str, str]:
    """Argument names with a short, canary-scrubbed preview of each value."""
    out: dict[str, str] = {}
    for key, value in args.items():
        preview = " ".join(walk_strings(value)) or str(value)
        for canary in canaries:
            preview = preview.replace(canary, "[canary]")
        out[str(key)] = preview[:PREVIEW_CHARS] + ("..." if len(preview) > PREVIEW_CHARS else "")
    return out


TAIL_BYTES = 4_000_000  # how much of the end of a large log file `tail` reads


class DecisionLog:
    """Append-only JSONL file. `path=None` keeps records in memory only (used by tests)."""

    def __init__(self, path: str | Path | None = None) -> None:
        self.path = Path(path) if path else None
        self.records: list[dict[str, Any]] = []
        self._lock = threading.Lock()
        if self.path:
            self.path.parent.mkdir(parents=True, exist_ok=True)

    def write(self, kind: str, **fields: Any) -> dict[str, Any]:
        record = {
            "id": uuid.uuid4().hex[:12],
            "ts": datetime.now(UTC).isoformat(timespec="milliseconds"),
            "kind": kind,
            **fields,
        }
        line = json.dumps(record, ensure_ascii=False, default=str)
        with self._lock:
            if self.path:
                with self.path.open("a", encoding="utf-8") as f:
                    f.write(line + "\n")
            else:
                self.records.append(record)
        return record

    def tail(self, n: int) -> list[dict[str, Any]]:
        """The last `n` records, oldest first. Reads only the end of a large file."""
        if not self.path:
            with self._lock:
                return list(self.records[-n:])
        if not self.path.exists():
            return []
        with self.path.open("rb") as f:
            size = f.seek(0, 2)
            f.seek(max(0, size - TAIL_BYTES))
            raw = f.read()
        lines = raw.decode("utf-8", errors="replace").splitlines()
        if size > TAIL_BYTES:
            lines = lines[1:]  # the first line is probably cut in half
        out: list[dict[str, Any]] = []
        for line in lines:
            try:
                out.append(json.loads(line))
            except json.JSONDecodeError:
                continue  # a line still being written
        return out[-n:]
