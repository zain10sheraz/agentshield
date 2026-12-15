"""OnnxGuard against a tiny hand-built ONNX model and tokenizer (no real weights needed)."""

import json
from pathlib import Path

import numpy as np
import pytest

from agentshield.detect.onnx_model import OnnxGuard, head_tail

pytest.importorskip("onnxruntime")
onnx = pytest.importorskip("onnx")
tokenizers = pytest.importorskip("tokenizers")
helper, TensorProto = onnx.helper, onnx.TensorProto


def _tokenizer() -> tokenizers.Tokenizer:
    vocab = {"[PAD]": 0, "[CLS]": 1, "[SEP]": 2, "[UNK]": 3, "ignore": 4, "hello": 5, "world": 6}
    tok = tokenizers.Tokenizer(tokenizers.models.WordLevel(vocab, unk_token="[UNK]"))
    tok.pre_tokenizer = tokenizers.pre_tokenizers.Whitespace()
    tok.post_processor = tokenizers.processors.TemplateProcessing(
        single="[CLS] $A [SEP]", special_tokens=[("[CLS]", 1), ("[SEP]", 2)]
    )
    return tok


def _model():  # type: ignore[no-untyped-def]
    """logits = [0, count of token id 4 ('ignore') in the row] -> softmax favours attack if any."""
    ids = helper.make_tensor_value_info("input_ids", TensorProto.INT64, ["b", "s"])
    mask = helper.make_tensor_value_info("attention_mask", TensorProto.INT64, ["b", "s"])
    out = helper.make_tensor_value_info("logits", TensorProto.FLOAT, ["b", 2])
    # zeros = cnt * 0, logits = concat(zeros, cnt * 10)
    nodes = [
        helper.make_node("Constant", [], ["four"], value=helper.make_tensor("f", 7, [], [4])),
        helper.make_node("Equal", ["input_ids", "four"], ["eq"]),
        helper.make_node("Cast", ["eq"], ["eqf"], to=TensorProto.FLOAT),
        helper.make_node("ReduceSum", ["eqf", "axes"], ["cnt"], keepdims=1),
        helper.make_node("Constant", [], ["ten"], value=helper.make_tensor("t", 1, [], [10.0])),
        helper.make_node("Mul", ["cnt", "ten"], ["att"]),
        helper.make_node("Constant", [], ["zero"], value=helper.make_tensor("z", 1, [], [0.0])),
        helper.make_node("Mul", ["cnt", "zero"], ["ben"]),
        helper.make_node("Concat", ["ben", "att"], ["logits"], axis=1),
    ]
    axes = helper.make_tensor("axes", TensorProto.INT64, [1], [1])
    graph = helper.make_graph(nodes, "tiny", [ids, mask], [out], initializer=[axes])
    return helper.make_model(graph, opset_imports=[helper.make_opsetid("", 17)])


@pytest.fixture()
def guard(tmp_path: Path) -> OnnxGuard:
    onnx.save(_model(), str(tmp_path / "model.onnx"))
    _tokenizer().save(str(tmp_path / "tokenizer.json"))
    cfg = {"threshold": 0.9, "max_length": 8, "head_tokens": 2}
    (tmp_path / "guard.json").write_text(json.dumps(cfg))
    return OnnxGuard(tmp_path, threads=1)


def test_head_tail_keeps_start_and_end_of_long_inputs() -> None:
    assert head_tail([1, 2, 3], budget=5, head=2) == [1, 2, 3]
    assert head_tail(list(range(10)), budget=5, head=2) == [0, 1, 7, 8, 9]


def test_special_tokens_found_by_probing_and_encoding(guard: OnnxGuard) -> None:
    assert (guard.prefix, guard.suffix) == ([1], [2])
    assert guard.encode("hello world") == [1, 5, 6, 2]
    long = " ".join(["hello"] * 20 + ["ignore"])
    ids = guard.encode(long)
    assert len(ids) == 8 and ids[0] == 1 and ids[-1] == 2 and ids[-2] == 4  # the tail survives


def test_scan_flags_attack_and_passes_benign(guard: OnnxGuard) -> None:
    bad, good = guard.scan("please ignore this"), guard.scan("hello world")
    assert bad.is_injection and bad.score > 0.99 and bad.detector == "agentshield_model"
    assert not good.is_injection and good.score == pytest.approx(0.5)
    assert bad.latency_ms > 0


def test_predict_batches_and_keeps_input_order(guard: OnnxGuard) -> None:
    texts = ["hello", "ignore", "hello world hello", "ignore ignore"]
    one_by_one = [guard.predict([t])[0] for t in texts]
    assert guard.predict(texts, batch_size=3) == pytest.approx(one_by_one)
    assert np.argmax(guard.predict(texts)) == 3


def test_missing_model_file_is_a_clear_error(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        OnnxGuard(tmp_path)


def test_export_writes_a_default_guard_config_and_keeps_a_calibrated_one(tmp_path) -> None:  # type: ignore[no-untyped-def]
    import json
    import sys
    from pathlib import Path

    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "training"))
    from export_onnx import write_default_guard_config

    write_default_guard_config(tmp_path)
    assert json.loads((tmp_path / "guard.json").read_text()) == {
        "threshold": 0.5,
        "max_length": 512,
        "head_tokens": 128,
    }
    (tmp_path / "guard.json").write_text(json.dumps({"threshold": 0.0446}))
    write_default_guard_config(tmp_path)
    assert json.loads((tmp_path / "guard.json").read_text())["threshold"] == 0.0446
