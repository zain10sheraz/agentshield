"""CI model gate: does this change make the guard worse?

    uv run python training/gate.py                      # download the pinned model, check
    uv run python training/gate.py --model-dir data/onnx/deberta_v3_small
    uv run python training/gate.py --update-baseline    # after an intended, reviewed change

Exit code 1 if any check fails. The report also goes to $GITHUB_STEP_SUMMARY when set.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from agentshield.eval import gate as g
from agentshield.eval.metrics import Metrics

FILES = ["config.json", "guard.json", "model.int8.onnx", "tokenizer.json"]


def fetch_model(repo: str, revision: str) -> str:
    from huggingface_hub import snapshot_download

    return snapshot_download(repo, revision=revision, allow_patterns=FILES)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model-dir", help="a local model folder instead of the pinned HF revision")
    ap.add_argument("--config", default="configs/gate.yaml")
    ap.add_argument("--update-baseline", action="store_true")
    ns = ap.parse_args()

    cfg = g.load_config(ns.config)
    model_dir = ns.model_dir or fetch_model(cfg.model["repo"], cfg.model["revision"])
    from agentshield.gateway.core import build_detector
    from agentshield.policy import load_policy

    detector = build_detector(load_policy(), model_dir)
    threshold = json.loads((Path(model_dir) / "guard.json").read_text())["threshold"]
    info = {**cfg.model, "threshold": threshold}

    def scan(text: str) -> tuple[bool, float, float]:
        r = detector.scan(text)
        return r.is_injection, r.score, r.latency_ms

    rows = g.load_gate_set(cfg.gate_set)
    current = g.evaluate(rows, scan)
    if ns.update_baseline:
        g.save_baseline(cfg.baseline, current, info)
        print(g.render(current, current, g.compare(current, current, cfg), info))
        print(f"baseline written to {cfg.baseline}")
        return 0

    baseline: dict[str, Metrics]
    baseline, base_info = g.load_baseline(cfg.baseline)
    checks = g.compare(current, baseline, cfg)
    text = g.render(current, baseline, checks, info)
    if base_info.get("threshold") != threshold:
        text += f"\nThreshold changed: {base_info.get('threshold')} -> {threshold}.\n"
    print(text)
    if summary := os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(summary, "a", encoding="utf-8") as f:
            f.write(text)
    return 0 if all(c.passed for c in checks) else 1


if __name__ == "__main__":
    sys.exit(main())
