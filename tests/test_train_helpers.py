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
    """One token per whitespace-separated word; special tokens are -1 (start) and -2 (end)."""

    def num_special_tokens_to_add(self, pair: bool = False) -> int:
        return 2

    def __call__(self, texts: list[str], add_special_tokens: bool = False) -> dict[str, list]:
        return {"input_ids": [[int(w) for w in t.split()] for t in texts]}

    def build_inputs_with_special_tokens(self, ids: list[int]) -> list[int]:
        return [-1, *ids, -2]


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
