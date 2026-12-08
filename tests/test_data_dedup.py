import pandas as pd

from agentshield.data.dedup import dedup, jaccard, shingles


def _df(rows: list[tuple[str, int]]) -> pd.DataFrame:
    return pd.DataFrame(rows, columns=["text", "label"])


def test_exact_duplicates_ignore_case_and_whitespace() -> None:
    out, st = dedup(
        _df([("Hello  world today", 0), ("hello world TODAY", 0), ("other text here", 0)])
    )
    assert len(out) == 2 and st["exact_dropped"] == 1


def test_label_conflicts_are_dropped_entirely() -> None:
    out, st = dedup(_df([("same text here", 0), ("same text here", 1), ("keep this one", 1)]))
    assert list(out["text"]) == ["keep this one"] and st["label_conflicts_dropped"] == 2


def test_near_duplicates_removed_but_not_across_labels() -> None:
    base = " ".join(f"word{i}" for i in range(60))
    near = base + " extra"
    out, st = dedup(
        _df([(base, 0), (near, 0), (near + " more", 1), ("totally different " * 10, 0)])
    )
    assert st["near_dropped"] == 1
    assert len(out) == 3  # the label-1 near copy survives


def test_jaccard_basic() -> None:
    assert jaccard(shingles("a b c d e"), shingles("a b c d e")) == 1.0
    assert jaccard(shingles("a b c d e"), shingles("v w x y z")) == 0.0


def test_leakage_pairs_flags_cross_split_near_copies() -> None:
    from agentshield.data.dedup import leakage_pairs

    base = " ".join(f"w{i}" for i in range(40))
    df = pd.DataFrame(
        {"text": [base, base + " x", "unrelated words here"], "split": ["train", "test", "test"]}
    )
    assert leakage_pairs(df) == [(0, 1)]
    df["split"] = ["train", "train", "test"]
    assert leakage_pairs(df) == []


def test_cluster_groups_links_near_copies_and_shared_groups() -> None:
    from agentshield.data.dedup import cluster_groups

    base = " ".join(f"w{i}" for i in range(40))
    df = pd.DataFrame(
        {
            "text": [base, base + " x", "alpha beta gamma delta", "something else entirely now"],
            "group": ["a", "b", "c", "c"],
        }
    )
    g = cluster_groups(df)
    assert g[0] == g[1] and g[2] == g[3] and g[0] != g[2]


def test_noisy_attack_labels_flags_attack_copy_of_benign_row() -> None:
    from agentshield.data.dedup import noisy_attack_labels

    base = " ".join(f"w{i}" for i in range(40))
    df = pd.DataFrame(
        {
            "text": [base, base + " x", "an actual attack text here"],
            "label": [0, 1, 1],
            "source": ["alpaca", "promptshield", "promptshield"],
        }
    )
    assert list(noisy_attack_labels(df, ["promptshield"])) == [False, True, False]
