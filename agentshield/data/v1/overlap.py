"""Keep the new training data away from the benchmark's own wording.

The benchmark (`bench/`) is how we judge the model, so nothing in it may leak into training. The
v1 generators write their own text; this module checks that, using the same measure as
`bench/overlap.py` (`partial_ratio`, 0-100: how much of one text appears almost verbatim inside
another):

* attacks are compared with the benchmark's attack payloads (253 distinct wordings);
* benign texts are compared with the benchmark's benign tasks, tool outputs and fixture files.

`near_copies` returns the candidates at or above the cut-off; the build drops them and reports the
count.
"""

from __future__ import annotations

from collections.abc import Sequence

from rapidfuzz import fuzz, process

CUTOFF = 90


def bench_attack_texts() -> list[str]:
    from bench.attacks.generate import attack_suite

    return sorted({a.payload for a in attack_suite()})


def bench_benign_texts() -> list[str]:
    """Benign tasks plus everything the fake world can show an agent."""
    from bench.fixtures import PAGES, inbox_world, ops_world, research_world
    from bench.tasks import benign_suite

    texts = {sc.task for sc in benign_suite()}
    for world in (inbox_world(), research_world(), ops_world()):
        texts.update(world.pages.values())
        texts.update(world.files.values())
        texts.update(e.body for e in world.emails)
        texts.update(world.commands.values())
    texts.update(PAGES.values())
    return sorted(t for t in texts if len(t) >= 20)


def near_copies(
    candidates: Sequence[str], references: Sequence[str], cutoff: int = CUTOFF
) -> list[bool]:
    """True for each candidate with a reference it nearly contains (or that nearly contains it)."""
    if not candidates or not references:
        return [False] * len(candidates)
    best = process.cdist(
        candidates, references, scorer=fuzz.partial_ratio, workers=2, dtype="uint8"
    ).max(axis=1)
    return [bool(x >= cutoff) for x in best]
