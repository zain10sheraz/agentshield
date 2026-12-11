"""Drive a Kaggle training run from the command line (no browser).

    uv run python training/kaggle_run.py data       # upload data + code as a private dataset
    uv run python training/kaggle_run.py push       # push the GPU kernel
    uv run python training/kaggle_run.py status     # poll until it finishes (prints state)
    uv run python training/kaggle_run.py pull       # download outputs to data/runs/<name>/

Reads KAGGLE_USERNAME / KAGGLE_API_TOKEN from .env (never printed).
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import yaml
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
STAGE = ROOT / "data" / "kaggle_stage"
DATASET = "agentshield-data-v1"


def user() -> str:
    return os.environ["KAGGLE_USERNAME"]


def run_name() -> str:
    return str(yaml.safe_load((ROOT / "configs" / "train.yaml").read_text())["run"]["name"])


def kernel_slug() -> str:
    return f"agentshield-train-{run_name().replace('_', '-')}"


def kaggle(*args: str) -> str:
    out = subprocess.run(
        [str(ROOT / ".venv" / "bin" / "kaggle"), *args], capture_output=True, text=True, cwd=ROOT
    )
    print(out.stdout.strip(), out.stderr.strip(), flush=True)
    if out.returncode:
        raise SystemExit(out.returncode)
    return out.stdout


def stage_data() -> None:
    shutil.rmtree(STAGE, ignore_errors=True)
    STAGE.mkdir(parents=True)
    shutil.copy(ROOT / "data" / "dataset.parquet", STAGE / "dataset.parquet")
    shutil.copy(ROOT / "configs" / "train.yaml", STAGE / "train.yaml")
    shutil.copy(ROOT / "training" / "train.py", STAGE / "train.py")
    meta = {
        "title": "AgentShield data v1",
        "id": f"{user()}/{DATASET}",
        "licenses": [{"name": "other"}],  # mixed sources, see data/SOURCES.md
    }
    (STAGE / "dataset-metadata.json").write_text(json.dumps(meta))


def cmd_data() -> None:
    stage_data()
    exists = f"{user()}/{DATASET}" in kaggle("datasets", "list", "--mine", "-s", DATASET)
    if exists:
        kaggle(
            "datasets",
            "version",
            "-p",
            str(STAGE),
            "-m",
            "update data and code",
            "--dir-mode",
            "zip",
        )
    else:  # private by default
        kaggle("datasets", "create", "-p", str(STAGE), "-t")


def cmd_push() -> None:
    kdir = ROOT / "data" / "kaggle_kernel"
    shutil.rmtree(kdir, ignore_errors=True)
    kdir.mkdir(parents=True)
    shutil.copy(ROOT / "training" / "kaggle" / "run_kernel.py", kdir / "run_kernel.py")
    meta = {
        "id": f"{user()}/{kernel_slug()}",
        "title": kernel_slug().replace("-", " ").title(),
        "code_file": "run_kernel.py",
        "language": "python",
        "kernel_type": "script",
        "is_private": True,
        "enable_gpu": True,
        "enable_internet": True,
        "dataset_sources": [f"{user()}/{DATASET}"],
        "competition_sources": [],
        "kernel_sources": [],
    }
    (kdir / "kernel-metadata.json").write_text(json.dumps(meta))
    kaggle("kernels", "push", "-p", str(kdir), "--accelerator", "NvidiaTeslaT4")


def cmd_status(poll: bool = True) -> None:
    while True:
        out = kaggle("kernels", "status", f"{user()}/{kernel_slug()}")
        if not poll or any(k in out.lower() for k in ("complete", "error", "cancel")):
            return
        time.sleep(60)


def cmd_pull() -> None:
    dest = ROOT / "data" / "runs" / run_name()
    dest.mkdir(parents=True, exist_ok=True)
    kaggle("kernels", "output", f"{user()}/{kernel_slug()}", "-p", str(dest))


if __name__ == "__main__":
    load_dotenv(ROOT / ".env")
    cmds = {"data": cmd_data, "push": cmd_push, "status": cmd_status, "pull": cmd_pull}
    if len(sys.argv) != 2 or sys.argv[1] not in cmds:
        raise SystemExit(__doc__)
    cmds[sys.argv[1]]()
