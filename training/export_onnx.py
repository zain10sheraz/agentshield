"""Export a fine-tuned run to ONNX (fp32) and check it against PyTorch.

    uv run python training/export_onnx.py deberta_v3_small

ONNX is a portable model file that runs without PyTorch (smaller install, faster on CPU).
Reads data/runs/<run>/model, writes data/onnx/<run>/model.onnx (+ config.json, tokenizer.json).
"""

from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]


def export(run: str, opset: int = 17) -> Path:
    import torch
    from transformers import AutoModelForSequenceClassification

    src = ROOT / "data" / "runs" / run / "model"
    out = ROOT / "data" / "onnx" / run
    out.mkdir(parents=True, exist_ok=True)
    # weights were saved in fp16 to halve the download; export from fp32 for accuracy
    model = AutoModelForSequenceClassification.from_pretrained(src, dtype=torch.float32).eval()
    ids = torch.randint(5, 1000, (2, 16))
    mask = torch.ones_like(ids)
    path = out / "model.onnx"
    with torch.no_grad():
        torch.onnx.export(
            model,
            (ids, mask),
            str(path),
            input_names=["input_ids", "attention_mask"],
            output_names=["logits"],
            dynamic_axes={
                "input_ids": {0: "batch", 1: "seq"},
                "attention_mask": {0: "batch", 1: "seq"},
                "logits": {0: "batch"},
            },
            opset_version=opset,
            dynamo=False,
        )
    for name in ("config.json", "tokenizer.json"):
        shutil.copy(src / name, out / name)
    check(model, path)
    write_default_guard_config(out)
    return path


def write_default_guard_config(out: Path) -> None:
    """A starting `guard.json` (threshold 0.5), so the exported folder loads in `OnnxGuard`.

    `training/calibrate_int8.py` replaces the threshold with the INT8 value chosen on the
    validation split. An existing file is kept, so a calibrated threshold is never overwritten."""
    cfg = out / "guard.json"
    if not cfg.exists():
        cfg.write_text(json.dumps({"threshold": 0.5, "max_length": 512, "head_tokens": 128}))


def check(model: object, path: Path) -> None:
    """The exported graph must give the same logits as PyTorch, also for other shapes."""
    import onnxruntime as ort
    import torch

    sess = ort.InferenceSession(str(path), providers=["CPUExecutionProvider"])
    worst = 0.0
    for batch, seq in ((1, 7), (3, 64), (1, 300)):
        ids = torch.randint(5, 1000, (batch, seq))
        mask = torch.ones_like(ids)
        mask[0, seq // 2 :] = 0  # some padding
        with torch.no_grad():
            ref = model(input_ids=ids, attention_mask=mask).logits.numpy()  # type: ignore[operator]
        got = sess.run(None, {"input_ids": ids.numpy(), "attention_mask": mask.numpy()})[0]
        worst = max(worst, float(np.abs(ref - got).max()))
    print(f"max |pytorch - onnx| logit difference over 3 shapes: {worst:.2e}")
    if worst > 1e-3:
        raise SystemExit("ONNX export does not match PyTorch")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    p = export(sys.argv[1])
    print(f"wrote {p} ({p.stat().st_size / 1e6:.0f} MB)")
