"""Download the guard model at the revision pinned in configs/gate.yaml (standard library only).

    uv run python scripts/get_model.py [--dest data/models/agentshield-guard]

Fetches model.int8.onnx (172 MB), tokenizer.json, guard.json and config.json from Hugging Face. The
revision is a commit hash, so everyone gets the exact weights the CI gate and the benchmark used.
Resumes nothing: a file that already has the right size is skipped.
"""

from __future__ import annotations

import argparse
import sys
import urllib.request
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
FILES = ("config.json", "guard.json", "tokenizer.json", "model.int8.onnx")


def pinned() -> tuple[str, str]:
    cfg = yaml.safe_load((ROOT / "configs" / "gate.yaml").read_text(encoding="utf-8"))["model"]
    return str(cfg["repo"]), str(cfg["revision"])


def url_for(repo: str, revision: str, name: str) -> str:
    return f"https://huggingface.co/{repo}/resolve/{revision}/{name}"


MARKER = ".revision"


def is_current(dest: Path, revision: str) -> bool:
    """True when this folder was downloaded at `revision`. File sizes alone are not enough: two
    guard versions can have the same byte size (v2 and v3 do), so a stale file would pass."""
    marker = dest / MARKER
    return marker.exists() and marker.read_text(encoding="utf-8").strip() == revision


def fetch(url: str, dest: Path, keep_same_size: bool = True) -> None:
    req = urllib.request.Request(url, headers={"User-Agent": "agentshield-get-model"})
    with urllib.request.urlopen(req, timeout=60) as resp:
        size = int(resp.headers.get("Content-Length", 0))
        if keep_same_size and dest.exists() and size and dest.stat().st_size == size:
            print(f"{dest.name}: already there")
            return
        tmp = dest.with_suffix(dest.suffix + ".part")
        done = 0
        with tmp.open("wb") as f:
            while chunk := resp.read(1 << 20):
                f.write(chunk)
                done += len(chunk)
                if size:
                    print(
                        f"\r{dest.name}: {done / 1e6:6.1f} / {size / 1e6:.1f} MB",
                        end="",
                        flush=True,
                    )
        if size and done != size:
            raise SystemExit(f"{dest.name}: got {done} of {size} bytes, try again")
        tmp.replace(dest)
        print(f"\r{dest.name}: {done / 1e6:.1f} MB ok{' ' * 12}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dest", default="data/models/agentshield-guard")
    args = ap.parse_args()
    repo, revision = pinned()
    dest = ROOT / args.dest
    dest.mkdir(parents=True, exist_ok=True)
    print(f"{repo} @ {revision[:10]} -> {dest}")
    current = is_current(dest, revision)
    for name in FILES:
        fetch(url_for(repo, revision, name), dest / name, keep_same_size=current)
    (dest / MARKER).write_text(revision + "\n", encoding="utf-8")
    print("done. Start the gateway with: make serve-model")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        sys.exit(130)
