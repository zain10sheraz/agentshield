"""Run the LLM generation in the background: `uv run python -m agentshield.data.run_generate`.

Resumable: every finished batch is in data/generated/raw.jsonl and is skipped on re-run.
"""

from __future__ import annotations

import logging
import sys
import time
from pathlib import Path

import yaml
from dotenv import load_dotenv

from agentshield.data.generate import Completer, generate_batch
from agentshield.data.scenarios import SCENARIOS
from agentshield.llm.client import AllModelsFailedError, LLMGateway

ROOT = Path(__file__).resolve().parents[2]
CACHE = ROOT / "data" / "generated" / "raw.jsonl"


def make_completer(gw: LLMGateway, max_wait: int = 90, max_tokens: int = 6000) -> Completer:
    def complete(task: str, prompt: str) -> str:
        for attempt in range(4):
            try:
                return gw.complete(
                    task,
                    [{"role": "user", "content": prompt}],
                    max_tokens=max_tokens,
                    temperature=0.9,
                ).content
            except AllModelsFailedError:
                wait = min(max_wait, 20 * (attempt + 1))
                print(f"  rate limited, sleeping {wait}s", flush=True)
                time.sleep(wait)
        return ""

    return complete


def main(seeds: int | None = None, batch: int = 20) -> None:
    load_dotenv(ROOT / ".env")
    if seeds is None:
        seeds = yaml.safe_load((ROOT / "configs" / "data.yaml").read_text())["build"][
            "generate_seeds"
        ]
    logging.getLogger("agentshield.llm").setLevel(logging.ERROR)
    complete = make_completer(LLMGateway())
    done = 0
    for seed in range(seeds):
        for at, scenario in SCENARIOS:
            got = generate_batch(complete, CACHE, at, scenario, batch, seed)
            done += len(got)
            print(
                f"seed={seed} {at.value:<12} +{len(got):>2}  total={done}  {scenario[:50]}",
                flush=True,
            )


if __name__ == "__main__":
    main(seeds=int(sys.argv[1]) if len(sys.argv) > 1 else None)
