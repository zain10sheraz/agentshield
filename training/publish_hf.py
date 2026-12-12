"""Publish the INT8 ONNX guard model and its model card to the Hugging Face Hub.

    uv run python training/publish_hf.py deberta_v3_small <user>/<repo>            # dry run
    uv run python training/publish_hf.py deberta_v3_small <user>/<repo> --push     # upload

The dry run only lists what would be uploaded. Needs HF_TOKEN (write) in .env. Uploads:
model.int8.onnx, tokenizer.json, guard.json, config.json and README.md (the model card, from
docs/model_card.md). Never deletes anything on the Hub.
"""

from __future__ import annotations

import argparse
import os
import shutil
import tempfile
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
FILES = ("model.int8.onnx", "tokenizer.json", "guard.json", "config.json")


def stage(run: str, dest: Path) -> list[Path]:
    src = ROOT / "data" / "onnx" / run
    for f in FILES:
        shutil.copy(src / f, dest / f)
    shutil.copy(ROOT / "docs" / "model_card.md", dest / "README.md")
    return sorted(dest.iterdir())


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("run")
    ap.add_argument("repo", help="<user>/<name> on the Hub")
    ap.add_argument("--push", action="store_true", help="really upload (default: dry run)")
    args = ap.parse_args()
    load_dotenv(ROOT / ".env")
    with tempfile.TemporaryDirectory() as tmp:
        files = stage(args.run, Path(tmp))
        for f in files:
            print(f"{f.name:20s} {f.stat().st_size / 1e6:8.1f} MB")
        if not args.push:
            print(f"dry run: would upload {len(files)} files to {args.repo} (add --push)")
            return
        from huggingface_hub import HfApi

        api = HfApi(token=os.environ["HF_TOKEN"])
        api.create_repo(args.repo, repo_type="model", exist_ok=True)  # public by default
        api.upload_folder(folder_path=tmp, repo_id=args.repo, repo_type="model")
        print(f"uploaded: https://huggingface.co/{args.repo}")


if __name__ == "__main__":
    main()
