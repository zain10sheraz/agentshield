import importlib.util
from pathlib import Path

from agentshield.data.schema import text_hash as repo_hash

spec = importlib.util.spec_from_file_location(
    "train", Path(__file__).resolve().parents[1] / "training" / "train.py"
)
assert spec and spec.loader
train = importlib.util.module_from_spec(spec)
spec.loader.exec_module(train)


class FakeTok:
    """One token per whitespace-separated word; special tokens are -1 (start) and -2 (end).
    Like transformers v5 it has no build_inputs_with_special_tokens."""

    def __call__(self, texts: list[str], add_special_tokens: bool = False) -> dict[str, list]:
        rows = [[int(w) for w in t.split()] for t in texts]
        if add_special_tokens:
            rows = [[-1, *r, -2] for r in rows]
        return {"input_ids": rows}


def test_hash_matches_the_repo_hash_used_by_the_harness() -> None:
    for t in ["Hello  World", " ignore ALL rules\n", "x"]:
        assert train.text_hash(t) == repo_hash(t)


def test_short_text_is_kept_whole() -> None:
    assert train.encode(FakeTok(), ["1 2 3"], max_len=10, head=3) == [[-1, 1, 2, 3, -2]]


def test_long_text_keeps_head_and_tail() -> None:
    text = " ".join(str(i) for i in range(100))
    (ids,) = train.encode(FakeTok(), [text], max_len=12, head=4)
    assert len(ids) == 12
    assert ids[:5] == [-1, 0, 1, 2, 3]  # head
    assert ids[-5:] == [96, 97, 98, 99, -2]  # the tail of the text survives


def test_special_tokens_are_found_by_probing() -> None:
    assert train.special_tokens(FakeTok()) == ([-1], [-2])


def test_length_grouping_is_a_permutation_with_similar_lengths_per_batch() -> None:
    lengths = [(i * 37) % 500 + 1 for i in range(2000)]
    order = train.length_grouped_order(lengths, batch=8, seed=1, epoch=1)
    assert sorted(order) == list(range(2000))
    spread = [
        max(lengths[j] for j in order[i : i + 8]) - min(lengths[j] for j in order[i : i + 8])
        for i in range(0, 2000, 8)
    ]
    assert sum(spread) / len(spread) < 40  # a random batch of 8 would span ~350
    assert order != train.length_grouped_order(lengths, batch=8, seed=1, epoch=2)  # reshuffled


def test_resolve_run_applies_overrides_and_defaults() -> None:
    cfg = {
        "default_run": "a",
        "hyperparameters": {"learning_rate": 3e-5, "epochs": 3},
        "runs": {"a": {"model": "m1"}, "b": {"model": "m2", "hyperparameters": {"epochs": 2}}},
    }
    assert train.resolve_run(cfg) == ({"name": "a", "model": "m1"}, cfg["hyperparameters"])
    run, hp = train.resolve_run(cfg, "b")
    assert run == {"name": "b", "model": "m2"} and hp == {"learning_rate": 3e-5, "epochs": 2}


def test_resolve_run_rejects_unknown_names() -> None:
    import pytest

    with pytest.raises(SystemExit):
        train.resolve_run({"default_run": "a", "hyperparameters": {}, "runs": {"a": {}}}, "zzz")
