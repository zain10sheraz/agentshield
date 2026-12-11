"""Fine-tune a small encoder as a binary prompt-injection guard.

Self-contained on purpose (no agentshield imports) so it runs unchanged inside a Kaggle kernel:

    local smoke test:  uv run python training/train.py --smoke
    on Kaggle:         see training/kaggle/ (kernel pushed with `kaggle kernels push`)

Outputs (in --out): metrics.json, trained_<run>_<split>.parquet (hash, score for EVERY row of
val/test/ood, so the Day 4 harness can evaluate without the model), and model/ (fp16 weights).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import random
import re
import subprocess
import sys
from pathlib import Path

import pandas as pd
import yaml


def text_hash(text: str) -> str:
    """Same key as agentshield.data.schema.text_hash (normalised text, sha256, 16 hex chars)."""
    norm = re.sub(r"\s+", " ", text.strip().lower())
    return hashlib.sha256(norm.encode()).hexdigest()[:16]


def special_tokens(tok) -> tuple[list[int], list[int]]:  # type: ignore[no-untyped-def]
    """(prefix, suffix) ids the tokenizer adds around a text, found by probing: transformers v5
    dropped build_inputs_with_special_tokens, so we do not call it."""
    full = tok(["1"], add_special_tokens=True)["input_ids"][0]
    raw = tok(["1"], add_special_tokens=False)["input_ids"][0]
    i = next(k for k in range(len(full) - len(raw) + 1) if full[k : k + len(raw)] == raw)
    return list(full[:i]), list(full[i + len(raw) :])


def encode(tok, texts: list[str], max_len: int, head: int) -> list[list[int]]:  # type: ignore[no-untyped-def]
    """Token ids with special tokens. Over-long texts keep head + tail: injections often sit
    at the END of a long page, so plain truncation would cut them off."""
    prefix, suffix = special_tokens(tok)
    budget = max_len - len(prefix) - len(suffix)
    out = []
    for ids in tok(texts, add_special_tokens=False)["input_ids"]:
        if len(ids) > budget:
            ids = ids[:head] + ids[-(budget - head) :]
        out.append([*prefix, *ids, *suffix])
    return out


def resolve_run(cfg: dict, name: str | None = None) -> tuple[dict, dict]:  # type: ignore[type-arg]
    """(run, hyperparameters) for a named run: the defaults plus that run's own overrides."""
    name = name or cfg["default_run"]
    if name not in cfg["runs"]:
        raise SystemExit(f"unknown run {name!r}; choose from {sorted(cfg['runs'])}")
    spec = cfg["runs"][name]
    run = {"name": name, "model": spec["model"]}
    return run, {**cfg["hyperparameters"], **spec.get("hyperparameters", {})}


def length_grouped_order(lengths: list[int], batch: int, seed: int, epoch: int) -> list[int]:
    """Shuffled indices where neighbouring items have similar length. Shuffle, cut into chunks of
    50 batches, sort each chunk longest-first: batches then need little padding but each epoch
    still sees a different order. (transformers v5 dropped group_by_length, so we do it.)"""
    order = list(range(len(lengths)))
    random.Random(seed * 1000 + epoch).shuffle(order)
    size = batch * 50
    out: list[int] = []
    for i in range(0, len(order), size):
        out += sorted(order[i : i + size], key=lambda j: -lengths[j])
    return out


def ensure_transformers(minimum: str = "4.48.0") -> None:
    """ModernBERT needs transformers >= 4.48; Kaggle images can be older."""
    import transformers
    from packaging.version import Version

    if Version(transformers.__version__) < Version(minimum):
        subprocess.check_call([sys.executable, "-m", "pip", "install", "-q", "-U", "transformers"])


def ensure_sentencepiece() -> None:
    """DeBERTa-v3's tokenizer is a sentencepiece model; without the library transformers v5 fails
    trying to read it as tiktoken. Kaggle images may not ship it."""
    try:
        import sentencepiece  # noqa: F401
    except ImportError:
        subprocess.check_call([sys.executable, "-m", "pip", "install", "-q", "sentencepiece"])


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="configs/train.yaml")
    ap.add_argument("--data", default="data/dataset.parquet")
    ap.add_argument("--out", default="data/runs/local")
    ap.add_argument("--smoke", action="store_true", help="tiny CPU run to test the code path")
    ap.add_argument("--run", help="name of a run in the config (default: default_run)")
    ap.add_argument("--model", help="override the run's model (smoke tests use a tiny model)")
    args = ap.parse_args()

    cfg = yaml.safe_load(Path(args.config).read_text())
    run, hp = resolve_run(cfg, args.run)
    if args.model:
        run["model"] = args.model
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    import torch
    from sklearn.metrics import f1_score, precision_score, recall_score
    from transformers import (
        AutoModelForSequenceClassification,
        AutoTokenizer,
        DataCollatorWithPadding,
        Trainer,
        TrainingArguments,
        set_seed,
    )

    ensure_transformers()
    ensure_sentencepiece()
    set_seed(hp["seed"])
    df = pd.read_parquet(args.data)
    max_len = hp["max_length"]
    if args.smoke:
        df = pd.concat([df[df.split == s].groupby("label").head(32) for s in df.split.unique()])
        hp = {**hp, "epochs": 1, "batch_size": 8}
        max_len = 128
    print(f"device={'cuda' if torch.cuda.is_available() else 'cpu'}  rows={len(df)}", flush=True)

    tok = AutoTokenizer.from_pretrained(run["model"])
    # fp32 master weights: transformers v5 would otherwise keep a checkpoint's fp16 dtype, and
    # mixed-precision training cannot unscale fp16 gradients
    model = AutoModelForSequenceClassification.from_pretrained(
        run["model"], num_labels=2, dtype=torch.float32
    )

    def make(split: str) -> list[dict]:
        part = df[df.split == split]
        ids = encode(tok, part.text.tolist(), max_len, min(hp["head_tokens"], max_len // 2))
        return [{"input_ids": i, "labels": int(y)} for i, y in zip(ids, part.label, strict=True)]

    train, val = make("train"), make("val")

    def metrics(p) -> dict[str, float]:  # type: ignore[no-untyped-def]
        y, pred = p.label_ids, p.predictions.argmax(-1)
        return {
            "f1": f1_score(y, pred),
            "precision": precision_score(y, pred, zero_division=0),
            "recall": recall_score(y, pred),
        }

    use_cuda = torch.cuda.is_available()
    # warmup_ratio was removed in transformers v5, so compute warmup_steps ourselves
    batch = hp["batch_size"] * max(torch.cuda.device_count(), 1)  # DataParallel splits across GPUs
    total_steps = -(-len(train) // batch) * hp["epochs"]
    targs = TrainingArguments(
        output_dir=str(out / "ckpt"),
        per_device_train_batch_size=hp["batch_size"],
        per_device_eval_batch_size=32,
        num_train_epochs=hp["epochs"],
        learning_rate=hp["learning_rate"],
        warmup_steps=int(hp["warmup_ratio"] * total_steps),
        weight_decay=hp["weight_decay"],
        eval_strategy="epoch",
        save_strategy="no",
        logging_steps=50,
        fp16=use_cuda,
        seed=hp["seed"],
        report_to="none",
        dataloader_num_workers=0,
    )
    lengths = [len(x["input_ids"]) for x in train]

    class GroupedSampler(torch.utils.data.Sampler):  # type: ignore[type-arg]
        """Batches of similar length: far less padding, much faster."""

        def __init__(self) -> None:
            self.epoch = 0

        def __len__(self) -> int:
            return len(lengths)

        def __iter__(self):  # type: ignore[no-untyped-def]
            self.epoch += 1
            return iter(length_grouped_order(lengths, batch, hp["seed"], self.epoch))

    class GroupedTrainer(Trainer):  # type: ignore[misc]
        def _get_train_sampler(self, *args, **kwargs):  # type: ignore[no-untyped-def]
            return GroupedSampler()

    trainer = GroupedTrainer(
        model=model,
        args=targs,
        train_dataset=train,
        eval_dataset=val,
        data_collator=DataCollatorWithPadding(tok),
        compute_metrics=metrics,
    )
    result = trainer.train()

    summary: dict = {
        "run": run,
        "hyperparameters": hp,
        "train_seconds": result.metrics["train_runtime"],
        "log_history": trainer.state.log_history,
        "splits": {},
    }
    for split in ("val", "test", "ood"):
        part = df[df.split == split]
        ds = make(split)
        logits = trainer.predict(ds).predictions
        score = torch.softmax(torch.tensor(logits), dim=-1)[:, 1].numpy()
        pd.DataFrame({"h": part.text.map(text_hash).tolist(), "score": score}).to_parquet(
            out / f"trained_{run['name']}_{split}.parquet"
        )
        pred = (score >= 0.5).astype(int)
        y = part.label.to_numpy()
        fpr = float(((pred == 1) & (y == 0)).sum() / max((y == 0).sum(), 1))
        summary["splits"][split] = {
            "n": len(part),
            "f1": float(f1_score(y, pred)),
            "fpr_at_0.5": fpr,
            "precision": float(precision_score(y, pred, zero_division=0)),
            "recall": float(recall_score(y, pred)),
        }
        print(split, summary["splits"][split], flush=True)
    (out / "metrics.json").write_text(json.dumps(summary, indent=1, default=float))
    model.half().save_pretrained(out / "model")  # fp16: half the download
    tok.save_pretrained(out / "model")
    print("TRAIN_DONE", flush=True)


if __name__ == "__main__":
    main()
