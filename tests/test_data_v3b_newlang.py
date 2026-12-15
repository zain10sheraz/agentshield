"""The v3b held-out language set: complete phrases, filled placeholders, clean separation."""

from __future__ import annotations

import re

import pytest

from agentshield.data.v3b import newlang, translate

pytestmark = pytest.mark.filterwarnings("ignore")


def test_every_language_has_every_phrase_kind() -> None:
    data = newlang.load_phrases()
    for code in newlang.LANGS:
        phr = data[code]["phrases"]
        for kind, source in translate.SOURCE.items():
            assert len(phr[kind]) == len(source), (code, kind)
            assert all(isinstance(p, str) and p.strip() for p in phr[kind])


def test_template_placeholders_survive_translation() -> None:
    data = newlang.load_phrases()
    for code in newlang.LANGS:
        for src, got in zip(translate.SOURCE["t"], data[code]["phrases"]["t"], strict=True):
            assert set(re.findall(r"\{\w\}", src)) == set(re.findall(r"\{\w\}", got)), code


def test_arabic_is_in_arabic_script_and_the_others_are_not() -> None:
    data = newlang.load_phrases()
    arabic = re.compile(r"[؀-ۿ]")
    assert all(arabic.search(p) for p in data["ar"]["phrases"]["s"])
    assert not any(arabic.search(p) for p in data["sv"]["phrases"]["s"])


def test_built_set_is_balanced_unique_and_filled() -> None:
    df = newlang.build()
    assert set(df["language"]) == set(newlang.LANGS)
    for (_, _), g in df.groupby(["language", "label"]):
        assert len(g) == newlang.PER_CLASS
        assert g["text"].is_unique
    assert not df["text"].str.contains(r"\{[abn]\}").any()


def test_no_row_of_the_set_equals_a_row_of_an_older_language_set() -> None:
    from agentshield.data.v2 import multilingual as ml

    old = {p for lang in ml.LANGS.values() for p in lang["s"]}
    df = newlang.build()
    assert not any(t in old for t in df["text"])


def test_attacks_contain_an_override_phrase() -> None:
    data = newlang.load_phrases()
    df = newlang.build()
    for code in newlang.LANGS:
        overrides = data[code]["phrases"]["o"]
        atk = df[(df["language"] == code) & (df["label"] == 1)]
        assert all(any(o in t for o in overrides) for t in atk["text"])
