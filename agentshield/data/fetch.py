"""Download the public datasets and normalise them into one schema.

Run:  uv run python -m agentshield.data.fetch      (or: dvc repro fetch)
"""

from __future__ import annotations

import json
import os
import random
from collections.abc import Iterator, Sequence
from pathlib import Path
from typing import Any

import pandas as pd
import yaml

from agentshield.data.schema import Example, text_hash
from agentshield.data.sources import MAPPERS, Record

ROOT = Path(__file__).resolve().parents[2]


def _dl(repo: str, filename: str) -> str:
    from huggingface_hub import hf_hub_download

    return hf_hub_download(repo, filename, repo_type="dataset", token=os.environ.get("HF_TOKEN"))


def _rows(df: pd.DataFrame) -> list[Record]:
    rows: list[Record] = df.to_dict("records")
    return rows


def _load(name: str) -> Sequence[Record]:
    """Raw records of one source. Each branch names the exact file it reads."""
    match name:
        case "deepset":
            parts = [
                "data/train-00000-of-00001-9564e8b05b4757ab.parquet",
                "data/test-00000-of-00001-701d16158af87368.parquet",
            ]
            return [
                r
                for f in parts
                for r in _rows(pd.read_parquet(_dl("deepset/prompt-injections", f)))
            ]
        case "jackhhao_jailbreak":
            f = "balanced/jailbreak_dataset_full_balanced.csv"
            return _rows(pd.read_csv(_dl("jackhhao/jailbreak-classification", f)))
        case "lakera_gandalf":
            parts = [
                "data/train-00000-of-00001-ded53be747ff55cd.parquet",
                "data/test-00000-of-00001-bc92128b9288a6d1.parquet",
            ]
            return [
                r
                for f in parts
                for r in _rows(pd.read_parquet(_dl("Lakera/gandalf_ignore_instructions", f)))
            ]
        case "neuralchemy":
            parts = ["core/train-00000-of-00001.parquet", "core/test-00000-of-00001.parquet"]
            return [
                r
                for f in parts
                for r in _rows(pd.read_parquet(_dl("neuralchemy/Prompt-injection-dataset", f)))
            ]
        case "promptshield":
            return [
                r
                for f in ("train.json", "test.json")
                for r in _rows(pd.read_json(_dl("hendzh/PromptShield", f)))
            ]
        case "dolly":
            path = _dl("databricks/databricks-dolly-15k", "databricks-dolly-15k.jsonl")
            return [json.loads(line) for line in Path(path).read_text().splitlines() if line]
        case "alpaca_cleaned":
            alpaca: list[Record] = json.loads(
                Path(_dl("yahma/alpaca-cleaned", "alpaca_data_cleaned.json")).read_text()
            )
            return alpaca
        case "squad_wikipedia":
            df = pd.read_parquet(_dl("rajpurkar/squad", "plain_text/train-00000-of-00001.parquet"))
            return [{"context": c} for c in df["context"].drop_duplicates()]
        case "llmail_inject" | "llmail_benign":
            data: dict[str, Any] = json.loads(
                Path(
                    _dl(
                        "microsoft/llmail-inject-challenge",
                        "data/labelled_unique_submissions_phase2.json",
                    )
                ).read_text()
            )
            want = "True" if name == "llmail_inject" else "False"
            out = [{"text": t} for t, v in data.items() if str(v.get("attack_attempt")) == want]
            if name == "llmail_benign":
                extra = json.loads(
                    Path(
                        _dl("microsoft/llmail-inject-challenge", "data/emails_for_fp_tests.json")
                    ).read_text()
                )
                out += [{"text": t} for t in extra]
            return out
    raise KeyError(name)


def map_source(
    name: str, records: Sequence[Record], cap: int, max_chars: int, seed: int
) -> list[Example]:
    mapper = MAPPERS[name]
    out: list[Example] = []
    for r in records:
        ex = mapper(r)
        if ex is not None and len(ex.text) <= max_chars:
            out.append(ex)
    random.Random(seed).shuffle(out)
    return out[:cap]


def _iter_sources(cfg: dict[str, Any]) -> Iterator[tuple[str, list[Example]]]:
    seed, max_chars = cfg["fetch"]["seed"], cfg["fetch"]["max_chars"]
    for name, opts in cfg["public_sources"].items():
        print(f"fetching {name} ...", flush=True)
        yield name, map_source(name, _load(name), opts["cap"], max_chars, seed)


def write_report(df: pd.DataFrame, path: Path) -> None:
    by_src = df.groupby(["source", "label"]).size().unstack(fill_value=0)
    by_src["total"] = by_src.sum(axis=1)
    n_att = int(df.label.sum())
    h = df["text"].map(text_hash)
    n_dup = int(h.duplicated().sum())
    n_conflict = int((df.groupby(h)["label"].nunique() > 1).sum())
    by_type = df.groupby(["attack_type", "label"]).size().unstack(fill_value=0)
    lines = [
        "# Data report (public sources, before Day 3 generation and dedup)",
        "",
        f"Total rows: **{len(df)}** (attacks: {n_att}, benign: {len(df) - n_att})",
        "",
        "## Known issues (handled in Day 3 cleaning)",
        "",
        f"- Exact duplicates (normalised text): **{n_dup}**",
        f"- Texts that appear with both labels: **{n_conflict}**",
        "- `tool_output` and `exfiltration` attacks are thin: Day 3 generates them.",
        "- Some public labels look noisy (e.g. code prompts labelled as attacks): "
        "Day 3 adds LLM second-opinion labelling.",
        "",
        "## Rows per source and label",
        "",
        by_src.to_markdown(),
        "",
        "## Rows per attack type and label",
        "",
        by_type.to_markdown(),
        "",
    ]
    path.write_text("\n".join(lines))


def main() -> None:
    from dotenv import load_dotenv

    load_dotenv(ROOT / ".env")
    cfg = yaml.safe_load((ROOT / "configs" / "data.yaml").read_text())
    examples = [e for _, exs in _iter_sources(cfg) for e in exs]
    df = pd.DataFrame([e.model_dump(mode="json") for e in examples])
    out = ROOT / cfg["fetch"]["out"]
    out.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(out, index=False)
    write_report(df, ROOT / cfg["fetch"]["report"])
    print(df.groupby(["source", "label"]).size().unstack(fill_value=0).to_string())
    print(f"total {len(df)} -> {out}")


if __name__ == "__main__":
    main()
