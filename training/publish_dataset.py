"""Publish the AgentShield-authored part of the dataset to the Hugging Face Hub.

    uv run python training/publish_dataset.py <user>/<repo>            # dry run
    uv run python training/publish_dataset.py <user>/<repo> --push     # upload

Only rows that contain no third-party text are uploaded: LLM output (`llm_*`), adaptive and
hard-benign rows (`v1_*`, built from code) and the challenge sets. Rows copied from public
datasets are NOT redistributed, and neither are the `tpl_*` template rows, because their
carriers are SQuAD / Dolly (CC-BY-SA) and LLMail (MIT) texts; `dvc repro` rebuilds them from
the original sources (`data/SOURCES.md`). The card is `data/DATASET_CARD.md` with a Hub header
and a note on this subset. Needs HF_TOKEN (write) in .env. Never deletes anything on the Hub.
"""

from __future__ import annotations

import argparse
import os
import tempfile
from pathlib import Path

import pandas as pd
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
OWN_PREFIXES = ("llm_", "v1_", "v2_", "v3_")

HEADER = """---
license: mit
language:
- en
task_categories:
- text-classification
tags:
- prompt-injection
- ai-agents
- security
- guardrails
pretty_name: AgentShield dataset (generated rows)
size_categories:
- 10K<n<100K
---

> **This repository holds only the rows that contain no third-party text** (LLM-generated rows,
> the code-generated adaptive, hard-benign, persona, multilingual and surface rows, and the
> challenge sets), all MIT. Public-dataset
> rows are not redistributed here, and neither are the template rows (their carriers are CC-BY-SA
> text). Both are rebuilt from the original sources by the pipeline in
> https://github.com/zain10sheraz/agentshield (`data/SOURCES.md`). Figures below describe the *full*
> v3 dataset used to train the current model; this subset has fewer rows (see "Files").

"""


def own_rows(frame: pd.DataFrame) -> pd.DataFrame:
    return frame[frame["source"].str.startswith(OWN_PREFIXES)].reset_index(drop=True)


def stage(dest: Path) -> dict[str, int]:
    full = pd.read_parquet(ROOT / "data" / "dataset_v3.parquet")
    own = own_rows(full)
    challenge = pd.concat(  # the v1, v2 and v3 sets (never trained on by any model)
        [
            pd.read_parquet(ROOT / "data" / "v1" / "challenge.parquet"),
            pd.read_parquet(ROOT / "data" / "v2" / "challenge.parquet"),
            pd.read_parquet(ROOT / "data" / "v3" / "challenge.parquet"),
        ],
        ignore_index=True,
    )
    own.to_parquet(dest / "generated_rows.parquet", index=False)
    challenge.to_parquet(dest / "challenge_sets.parquet", index=False)
    attacks = int(own["label"].sum())
    files = (
        "\n\n## Files\n\n"
        f"- `generated_rows.parquet`: {len(own):,} rows "
        f"({attacks:,} attacks / {len(own) - attacks:,} benign); columns "
        "`text, label, attack_type, source, group, split`.\n"
        f"- `challenge_sets.parquet`: {len(challenge):,} rows that no model trains on; columns "
        "`text, label, attack_type, source, carrier, mutation, voice, tag, split, group`.\n"
    )
    card = (ROOT / "data" / "DATASET_CARD.md").read_text()
    (dest / "README.md").write_text(HEADER + card.rstrip() + files)
    return {"generated": len(own), "challenge": len(challenge)}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("repo", help="<user>/<name> on the Hub")
    ap.add_argument("--push", action="store_true", help="really upload (default: dry run)")
    args = ap.parse_args()
    load_dotenv(ROOT / ".env")
    with tempfile.TemporaryDirectory() as tmp:
        counts = stage(Path(tmp))
        for f in sorted(Path(tmp).iterdir()):
            print(f"{f.name:26s} {f.stat().st_size / 1e6:7.2f} MB")
        print(counts)
        if not args.push:
            print(f"dry run: nothing uploaded to {args.repo} (add --push)")
            return
        from huggingface_hub import HfApi

        api = HfApi(token=os.environ["HF_TOKEN"])
        api.create_repo(args.repo, repo_type="dataset", exist_ok=True)
        api.upload_folder(folder_path=tmp, repo_id=args.repo, repo_type="dataset")
        print(f"uploaded: https://huggingface.co/datasets/{args.repo}")


if __name__ == "__main__":
    main()
