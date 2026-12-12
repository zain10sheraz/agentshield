"""INT8 dynamic quantization of an exported ONNX model.

    uv run python training/quantize.py deberta_v3_small [--per-channel] [--keep-head]
                                       [--keep-embeddings] [--out model.int8.onnx]

Dynamic quantization stores the weights of matrix multiplications as 8-bit integers and
quantizes activations on the fly: no calibration data needed, faster on CPU, with an accuracy
cost that is measured on the frozen sets (Day 7). Options that trade size/speed for accuracy:
  --per-channel      one weight scale per output row instead of one per matrix
  --keep-head        leave the pooler and classifier layers in fp32
  --keep-embeddings  leave the (large) word-embedding table in fp32
  --ffn-only         quantize only the feed-forward layers; attention stays fp32
"""

from __future__ import annotations

import argparse
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HEAD_NODES = ["/pooler/dense/Gemm", "/classifier/Gemm"]


def quantize(
    run: str,
    out_name: str = "model.int8.onnx",
    per_channel: bool = False,
    keep_head: bool = False,
    keep_embeddings: bool = False,
    ffn_only: bool = False,
) -> Path:
    from onnxruntime.quantization import QuantType, quantize_dynamic

    d = ROOT / "data" / "onnx" / run
    out = d / out_name
    ops = ["MatMul", "Gemm"] if keep_embeddings or ffn_only else None  # None = default set
    exclude = list(HEAD_NODES) if keep_head or ffn_only else []
    if ffn_only:
        import onnx

        graph = onnx.load(str(d / "model.onnx"), load_external_data=False).graph
        exclude += [n.name for n in graph.node if n.op_type == "MatMul" and "/attention/" in n.name]
    quantize_dynamic(
        str(d / "model.onnx"),
        str(out),
        weight_type=QuantType.QInt8,
        per_channel=per_channel,
        op_types_to_quantize=ops,
        nodes_to_exclude=exclude or None,
    )
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("run")
    ap.add_argument("--out", default="model.int8.onnx")
    ap.add_argument("--per-channel", action="store_true")
    ap.add_argument("--keep-head", action="store_true")
    ap.add_argument("--keep-embeddings", action="store_true")
    ap.add_argument("--ffn-only", action="store_true")
    a = ap.parse_args()
    p = quantize(a.run, a.out, a.per_channel, a.keep_head, a.keep_embeddings, a.ffn_only)
    print(f"wrote {p} ({p.stat().st_size / 1e6:.0f} MB)")
