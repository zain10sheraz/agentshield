"""The fine-tuned guard model: INT8 ONNX, runs on CPU without PyTorch or transformers.

A model directory holds `model.int8.onnx` (or `model.onnx`), `tokenizer.json` and `guard.json`
(threshold, max_length, head_tokens, written when the model is exported). Install the
`serve` extra: onnxruntime + tokenizers.
"""

from __future__ import annotations

import json
import time
from pathlib import Path

import numpy as np

from agentshield.detect.base import ScanResult, Source

MODEL_FILES = ("model.int8.onnx", "model.onnx")


def head_tail(ids: list[int], budget: int, head: int) -> list[int]:
    """Keep the first `head` and the last `budget - head` tokens of an over-long text.

    Injections often sit at the END of a long page, so plain truncation would cut them off.
    Must match training/train.py exactly, or the model sees inputs it was not trained on.
    """
    if len(ids) <= budget:
        return ids
    return ids[:head] + ids[-(budget - head) :]


class OnnxGuard:
    name = "agentshield_model"

    def __init__(self, model_dir: str | Path, threads: int | None = 2) -> None:
        d = Path(model_dir)
        path = next((d / f for f in MODEL_FILES if (d / f).exists()), None)
        if path is None:  # check first: a wrong directory is the likeliest mistake
            raise FileNotFoundError(f"no {' or '.join(MODEL_FILES)} in {d}")

        import onnxruntime as ort
        from tokenizers import Tokenizer

        cfg = json.loads((d / "guard.json").read_text())
        self.threshold: float = float(cfg["threshold"])
        self.max_length: int = int(cfg["max_length"])
        self.head_tokens: int = int(cfg["head_tokens"])
        self.model_file = path.name

        self.tok = Tokenizer.from_file(str(d / "tokenizer.json"))
        self.pad_id: int = self.tok.token_to_id("[PAD]") or 0
        # the special tokens the tokenizer adds around a text (found by probing, as in training)
        full = self.tok.encode("1", add_special_tokens=True).ids
        raw = self.tok.encode("1", add_special_tokens=False).ids
        i = next(k for k in range(len(full) - len(raw) + 1) if full[k : k + len(raw)] == raw)
        self.prefix, self.suffix = full[:i], full[i + len(raw) :]

        opts = ort.SessionOptions()
        if threads:
            opts.intra_op_num_threads = threads
        self.session = ort.InferenceSession(
            str(path), sess_options=opts, providers=["CPUExecutionProvider"]
        )

    def encode(self, text: str) -> list[int]:
        budget = self.max_length - len(self.prefix) - len(self.suffix)
        ids = self.tok.encode(text, add_special_tokens=False).ids
        return [*self.prefix, *head_tail(ids, budget, self.head_tokens), *self.suffix]

    def _logits(self, batch: list[list[int]]) -> np.ndarray:
        width = max(len(x) for x in batch)
        ids = np.full((len(batch), width), self.pad_id, dtype=np.int64)
        mask = np.zeros((len(batch), width), dtype=np.int64)
        for i, x in enumerate(batch):
            ids[i, : len(x)] = x
            mask[i, : len(x)] = 1
        out = self.session.run(None, {"input_ids": ids, "attention_mask": mask})[0]
        return np.asarray(out)

    def predict(self, texts: list[str], batch_size: int = 16) -> list[float]:
        """P(injection) for each text. Texts are batched by length to keep padding small."""
        enc = [self.encode(t) for t in texts]
        order = sorted(range(len(enc)), key=lambda i: len(enc[i]))
        scores = [0.0] * len(texts)
        for s in range(0, len(order), batch_size):
            idx = order[s : s + batch_size]
            z = self._logits([enc[i] for i in idx])
            z = z - z.max(axis=-1, keepdims=True)
            p = np.exp(z) / np.exp(z).sum(axis=-1, keepdims=True)
            for i, v in zip(idx, p[:, 1], strict=True):
                scores[i] = float(v)
        return scores

    def scan(self, text: str, source: Source = Source.TOOL_OUTPUT) -> ScanResult:
        t0 = time.perf_counter()
        score = self.predict([text], batch_size=1)[0]
        flagged = score >= self.threshold
        return ScanResult(
            is_injection=flagged,
            score=score,
            detector=self.name,
            reasons=[f"model score {score:.3f} >= threshold {self.threshold:.4f}"]
            if flagged
            else [],
            latency_ms=(time.perf_counter() - t0) * 1000,
        )
