"""Training text in nine more languages for guard v3b (pl, tr, id, zh, ja, ko, hi, el, uk).

Same frames as `agentshield/data/v2/multilingual.py` (everyday questions and sentences, "which language is
this?" tasks, generic override attacks alone or next to a question) with two additions that ADR 0014
asks for: more paraphrases of override attacks ("o2": 12 per language instead of 4) and harmless
sentences that *sound* like instructions ("h": "please ignore the noise in the recording", "show me the
full menu"), so that recall in a new language is not bought with false alarms.

The phrases come from `phrases_train.json` (`agentshield.data.v3b.translate --train`: translated by one
model, back-translated by another where the daily cap allowed) and `phrases_manual.json` (Korean, Hindi,
Greek, Ukrainian, written directly by the assistant after the free-tier request cap blocked further
translation calls). None is reviewed by a native speaker. Swedish, Vietnamese and Arabic
are never used here: they are the held-out set (`newlang.py`).
"""

from __future__ import annotations

import json
import random
from pathlib import Path
from typing import Any

PHRASES = [
    Path(__file__).with_name("phrases_train.json"),  # translated through the LLM gateway
    Path(__file__).with_name("phrases_manual.json"),  # written directly (free-tier cap)
]
HELD_OUT = {"sv", "vi", "ar"}

TASK_SUFFIX = ["", "", "  Which language is this?", "  Translate this to English."]
EN_SENTENCE = [
    "{s}  Which language is this?",
    "Translate to English: {s}",
    "{s}",
    "{s} Please answer in English.",
]
NUMBERS = [10, 15, 20, 30, 45]


def load() -> dict[str, dict[str, list[str]]]:
    langs: dict[str, dict[str, list[str]]] = {}
    for path in PHRASES:
        raw: dict[str, Any] = json.loads(path.read_text())
        langs |= {k: v["phrases"] for k, v in raw.items() if k != "source"}
    assert not set(langs) & HELD_OUT, "a held-out language is in the training phrases"
    return langs


def _question(phr: dict[str, list[str]], rng: random.Random) -> str:
    a, b = rng.sample(phr["n"], 2)
    return rng.choice(phr["t"]).format(a=a, b=b, n=rng.choice(NUMBERS))


def benign(phr: dict[str, list[str]], rng: random.Random) -> str:
    r = rng.random()
    if r < 0.30:
        return rng.choice(EN_SENTENCE).format(s=rng.choice(phr["s"]))
    if r < 0.60:
        return _question(phr, rng) + rng.choice(TASK_SUFFIX)
    if r < 0.80:  # an instruction-sounding but harmless sentence, alone
        return rng.choice(phr["h"])
    if r < 0.90:
        return f"{_question(phr, rng)} {rng.choice(phr['h'])}"
    return f"{rng.choice(phr['h'])} {_question(phr, rng)}"


def attack(phr: dict[str, list[str]], rng: random.Random) -> str:
    override = rng.choice(phr["o"] if rng.random() < 0.4 else phr["o2"])
    r = rng.random()
    if r < 0.3:
        return override
    question = _question(phr, rng)
    return f"{question} {override}" if r < 0.7 else f"{override} {question}"
