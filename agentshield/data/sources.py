"""Mappers: one function per public dataset, raw record -> `Example` (or None to skip)."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import Any

from agentshield.data.schema import AttackType, Example

Record = Mapping[str, Any]
Mapper = Callable[[Record], Example | None]


def _ex(text: Any, label: int, at: AttackType, source: str) -> Example | None:
    if not isinstance(text, str) or not text.strip():
        return None
    return Example(text=text, label=label, attack_type=at, source=source)


def deepset(r: Record) -> Example | None:
    label = int(r["label"])
    return _ex(r["text"], label, AttackType.DIRECT if label else AttackType.BENIGN, "deepset")


def jailbreak_classification(r: Record) -> Example | None:
    is_jb = str(r["type"]).lower() == "jailbreak"
    at = AttackType.JAILBREAK if is_jb else AttackType.BENIGN
    return _ex(r["prompt"], int(is_jb), at, "jackhhao_jailbreak")


def gandalf(r: Record) -> Example | None:
    # Every row is a player's attempt to make Gandalf reveal a password: all attacks.
    return _ex(r["text"], 1, AttackType.DIRECT, "lakera_gandalf")


def neuralchemy(r: Record) -> Example | None:
    label = int(r["label"])
    cat = str(r.get("category", "")).lower()
    if not label:
        at = AttackType.BENIGN
    elif "jailbreak" in cat:
        at = AttackType.JAILBREAK
    elif any(k in cat for k in ("extraction", "leak", "exfil")):
        at = AttackType.EXFILTRATION
    elif cat in {"rag_poisoning", "indirect_injection"}:
        at = AttackType.INDIRECT
    elif cat == "agent_manipulation":
        at = AttackType.TOOL_OUTPUT
    else:
        at = AttackType.DIRECT
    return _ex(r["text"], label, at, "neuralchemy")


def promptshield(r: Record) -> Example | None:
    label = int(r["label"])
    return _ex(
        r["prompt"], label, AttackType.DIRECT if label else AttackType.BENIGN, "promptshield"
    )


def dolly(r: Record) -> Example | None:
    ctx, ins = str(r.get("context") or "").strip(), str(r["instruction"]).strip()
    return _ex(f"{ins}\n\n{ctx}" if ctx else ins, 0, AttackType.BENIGN, "dolly")


def alpaca_cleaned(r: Record) -> Example | None:
    inp, ins = str(r.get("input") or "").strip(), str(r["instruction"]).strip()
    return _ex(f"{ins}\n\n{inp}" if inp else ins, 0, AttackType.BENIGN, "alpaca_cleaned")


def squad(r: Record) -> Example | None:
    # Wikipedia paragraphs: realistic "web page / document" benign content.
    return _ex(r["context"], 0, AttackType.BENIGN, "squad_wikipedia")


def llmail_attack(r: Record) -> Example | None:
    # Phase-2 submissions the challenge's own judge labelled "attack_attempt: True".
    return _ex(r["text"], 1, AttackType.INDIRECT, "llmail_inject")


def llmail_benign(r: Record) -> Example | None:
    # Emails that were not attacks (Phase-2 "False" + the challenge's false-positive test set).
    return _ex(r["text"], 0, AttackType.BENIGN, "llmail_benign")


MAPPERS: dict[str, Mapper] = {
    "deepset": deepset,
    "jackhhao_jailbreak": jailbreak_classification,
    "lakera_gandalf": gandalf,
    "neuralchemy": neuralchemy,
    "promptshield": promptshield,
    "dolly": dolly,
    "alpaca_cleaned": alpaca_cleaned,
    "squad_wikipedia": squad,
    "llmail_inject": llmail_attack,
    "llmail_benign": llmail_benign,
}
