"""Second-opinion labelling run (resumable).

Run: `uv run python -m agentshield.data.run_label [max_calls]`.

Order: template control sample (measures the judge on known labels), LLM-generated rows,
then the noisiest public source (promptshield), then neuralchemy.
"""

from __future__ import annotations

import logging
import sys

import pandas as pd
import yaml
from dotenv import load_dotenv

from agentshield.data.build import LABELS, ROOT, assemble
from agentshield.data.label import label_batch, load_labels
from agentshield.data.run_generate import make_completer
from agentshield.data.schema import text_hash
from agentshield.llm.client import LLMGateway


def targets(df: pd.DataFrame, control: int = 300) -> list[str]:
    tpl = (
        df[df.source.str.startswith("tpl_")].drop_duplicates("text").sample(control, random_state=1)
    )
    gen = df[df.source.str.startswith("llm_")]
    pub = [
        df[df.source == s].sample(frac=1, random_state=2) for s in ("promptshield", "neuralchemy")
    ]
    texts: list[str] = pd.concat([tpl, gen, *pub])["text"].tolist()
    return texts


def main(max_calls: int | None = None, batch: int = 20) -> None:
    load_dotenv(ROOT / ".env")
    logging.getLogger("agentshield.llm").setLevel(logging.ERROR)
    cfg = yaml.safe_load((ROOT / "configs" / "data.yaml").read_text())
    max_calls = max_calls if max_calls is not None else cfg["build"]["label_max_calls"]
    texts = targets(assemble(cfg))
    done = load_labels(LABELS)
    todo = [t for t in texts if text_hash(t) not in done]
    print(f"{len(texts)} targets, {len(todo)} to label", flush=True)
    # the reply is a short list; a big max_tokens would count against Groq's per-minute budget
    complete = make_completer(LLMGateway(), max_tokens=1500)
    for n, i in enumerate(range(0, len(todo), batch)):
        if n >= max_calls:
            break
        got = label_batch(complete, LABELS, todo[i : i + batch])
        print(
            f"batch {n} {'ok' if got else 'FAILED'}  labelled={len(load_labels(LABELS))}",
            flush=True,
        )


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else None)
