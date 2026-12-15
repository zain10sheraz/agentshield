"""Drive a Kaggle training run from the command line (no browser).

    uv run python training/kaggle_run.py data [v1..v5]  # upload data + code (private dataset)
    uv run python training/kaggle_run.py push <run>    # push the GPU kernel for a named run
    uv run python training/kaggle_run.py status <run>  # poll until it finishes (prints state)
    uv run python training/kaggle_run.py pull <run>    # download outputs to data/runs/<run>/

<run> is a key of `runs:` in configs/train.yaml.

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
# data version -> (Kaggle dataset slug, local parquet). Old versions stay so old runs reproduce.
DATASETS = {
    "v1": ("agentshield-data-v1", "dataset.parquet"),
    "v2": ("agentshield-data-v2", "dataset_v1.parquet"),  # dataset v1 = adaptive + hard benign
    "v3": ("agentshield-data-v3", "dataset_v2.parquet"),  # dataset v2 = personas + multilingual
    "v4": ("agentshield-data-v4", "dataset_v3.parquet"),  # dataset v3 = surface pairs (ADR 0013)
    "v5": ("agentshield-data-v5", "dataset_v3b.parquet"),  # dataset v3b = languages + more surfaces
}


def user() -> str:
    return os.environ["KAGGLE_USERNAME"]


def check_run(name: str) -> str:
    runs = yaml.safe_load((ROOT / "configs" / "train.yaml").read_text())["runs"]
    if name not in runs:
        raise SystemExit(f"unknown run {name!r}; choose from {sorted(runs)}")
    return name


def run_data(name: str) -> str:
    """Data version a run trains on (`dataset:` in configs/train.yaml, default v1)."""
    runs = yaml.safe_load((ROOT / "configs" / "train.yaml").read_text())["runs"]
    return str(runs[name].get("dataset", "v1"))


def kernel_slug(name: str) -> str:
    return f"agentshield-train-{name.replace('_', '-')}"


def kaggle(*args: str) -> str:
    out = subprocess.run(
        [str(ROOT / ".venv" / "bin" / "kaggle"), *args], capture_output=True, text=True, cwd=ROOT
    )
    print(out.stdout.strip(), out.stderr.strip(), flush=True)
    if out.returncode:
        raise SystemExit(out.returncode)
    return out.stdout


def stage_data(version: str) -> str:
    slug, parquet = DATASETS[version]
    shutil.rmtree(STAGE, ignore_errors=True)
    STAGE.mkdir(parents=True)
    shutil.copy(ROOT / "data" / parquet, STAGE / "dataset.parquet")
    shutil.copy(ROOT / "configs" / "train.yaml", STAGE / "train.yaml")
    shutil.copy(ROOT / "training" / "train.py", STAGE / "train.py")
    meta = {
        "title": f"AgentShield data {version}",
        "id": f"{user()}/{slug}",
        "licenses": [{"name": "other"}],  # mixed sources, see data/SOURCES.md
    }
    (STAGE / "dataset-metadata.json").write_text(json.dumps(meta))
    return slug


def cmd_data(version: str = "v1") -> None:
    slug = stage_data(version)
    exists = f"{user()}/{slug}" in kaggle("datasets", "list", "--mine", "-s", slug)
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


def cmd_push(name: str) -> None:
    kdir = ROOT / "data" / "kaggle_kernel"
    shutil.rmtree(kdir, ignore_errors=True)
    kdir.mkdir(parents=True)
    entry = (ROOT / "training" / "kaggle" / "run_kernel.py").read_text()
    (kdir / "run_kernel.py").write_text(entry.replace("__RUN__", name))
    meta = {
        "id": f"{user()}/{kernel_slug(name)}",
        "title": kernel_slug(name).replace("-", " ").title(),
        "code_file": "run_kernel.py",
        "language": "python",
        "kernel_type": "script",
        "is_private": True,
        "enable_gpu": True,
        "enable_internet": True,
        "dataset_sources": [f"{user()}/{DATASETS[run_data(name)][0]}"],
        "competition_sources": [],
        "kernel_sources": [],
    }
    (kdir / "kernel-metadata.json").write_text(json.dumps(meta))
    kaggle("kernels", "push", "-p", str(kdir), "--accelerator", "NvidiaTeslaT4")


def cmd_status(name: str, poll: bool = True) -> None:
    while True:
        out = kaggle("kernels", "status", f"{user()}/{kernel_slug(name)}")
        if not poll or any(k in out.lower() for k in ("complete", "error", "cancel")):
            return
        time.sleep(60)


def cmd_pull(name: str) -> None:
    dest = ROOT / "data" / "runs" / name
    dest.mkdir(parents=True, exist_ok=True)
    kaggle("kernels", "output", f"{user()}/{kernel_slug(name)}", "-p", str(dest))


if __name__ == "__main__":
    load_dotenv(ROOT / ".env")
    args = sys.argv[1:]
    if args and args[0] == "data" and len(args) <= 2 and (args[1:] or ["v1"])[0] in DATASETS:
        cmd_data(*args[1:])
    elif len(args) == 2 and args[0] in ("push", "status", "pull"):
        {"push": cmd_push, "status": cmd_status, "pull": cmd_pull}[args[0]](check_run(args[1]))
    else:
        raise SystemExit(__doc__)
