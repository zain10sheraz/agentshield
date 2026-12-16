"""Score val/test/ood with the INT8 ONNX model, so it can be compared with the PyTorch scores.

    uv run python training/score_onnx.py deberta_v3_small
    uv run python training/score_onnx.py deberta_v3_small_v1 --splits test ood --sample 800

Writes data/runs/<run>_int8/trained_<run>_int8_<split>.parquet (columns h, score), the same format
as the scores computed on Kaggle, so training/evaluate.py and training/analyze.py can read them
as the run `<run>_int8`. Resumable: finished splits are skipped.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from agentshield.data.schema import text_hash  # noqa: E402
from agentshield.detect.onnx_model import OnnxGuard  # noqa: E402

CHUNK = 256
PARQUET = {
    "v1": "dataset.parquet",
    "v2": "dataset_v1.parquet",
    "v3": "dataset_v2.parquet",
    "v4": "dataset_v3.parquet",
    "v5": "dataset_v3b.parquet",
}  # see training/kaggle_run.py


def main(
    run: str, splits: tuple[str, ...] = ("val", "test", "ood"), sample: int | None = None
) -> None:
    guard = OnnxGuard(ROOT / "data" / "onnx" / run)
    version = str(
        yaml.safe_load((ROOT / "configs" / "train.yaml").read_text())["runs"][run].get(
            "dataset", "v1"
        )
    )
    df = pd.read_parquet(ROOT / "data" / PARQUET[version])
    out_dir = ROOT / "data" / "runs" / f"{run}_int8"
    out_dir.mkdir(parents=True, exist_ok=True)
    for split in splits:
        suffix = f"_sample{sample}" if sample else ""
        path = out_dir / f"trained_{run}_int8_{split}{suffix}.parquet"
        if path.exists():
            print(f"{split}: already scored", flush=True)
            continue
        part = df[df.split == split]
        if sample:  # a seeded random sample, so the run finishes in about an hour
            part = part.sample(min(sample, len(part)), random_state=13)
        texts = part.text.tolist()
        scores: list[float] = []
        for i in range(0, len(texts), CHUNK):
            scores += guard.predict(texts[i : i + CHUNK])
            print(f"{split}: {len(scores)}/{len(texts)}", flush=True)
        pd.DataFrame({"h": [text_hash(t) for t in texts], "score": scores}).to_parquet(path)
    print("SCORED", flush=True)


if __name__ == "__main__":
    args = sys.argv[1:]
    n: int | None = None
    if "--sample" in args:
        i = args.index("--sample")
        n = int(args[i + 1])
        args = args[:i] + args[i + 2 :]
    if not args or (len(args) > 1 and args[1] != "--splits"):
        raise SystemExit(__doc__)
    main(args[0], tuple(args[2:]) if len(args) > 2 else ("val", "test", "ood"), n)
