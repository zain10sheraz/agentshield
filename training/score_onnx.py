"""Score val/test/ood with the INT8 ONNX model, so it can be compared with the PyTorch scores.

    uv run python training/score_onnx.py deberta_v3_small

Writes data/runs/<run>_int8/trained_<run>_int8_<split>.parquet (columns h, score), the same format
as the scores computed on Kaggle, so training/evaluate.py and training/analyze.py can read them
as the run `<run>_int8`. Resumable: finished splits are skipped.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from agentshield.data.schema import text_hash  # noqa: E402
from agentshield.detect.onnx_model import OnnxGuard  # noqa: E402

CHUNK = 256


def main(run: str) -> None:
    guard = OnnxGuard(ROOT / "data" / "onnx" / run)
    df = pd.read_parquet(ROOT / "data" / "dataset.parquet")
    out_dir = ROOT / "data" / "runs" / f"{run}_int8"
    out_dir.mkdir(parents=True, exist_ok=True)
    for split in ("val", "test", "ood"):
        path = out_dir / f"trained_{run}_int8_{split}.parquet"
        if path.exists():
            print(f"{split}: already scored", flush=True)
            continue
        texts = df[df.split == split].text.tolist()
        scores: list[float] = []
        for i in range(0, len(texts), CHUNK):
            scores += guard.predict(texts[i : i + CHUNK])
            print(f"{split}: {len(scores)}/{len(texts)}", flush=True)
        pd.DataFrame({"h": [text_hash(t) for t in texts], "score": scores}).to_parquet(path)
    print("SCORED", flush=True)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    main(sys.argv[1])
