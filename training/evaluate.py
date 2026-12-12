"""Evaluate a guard model on the frozen test and OOD sets.

    uv run python training/evaluate.py rules protectai llm_judge promptguard
    uv run python training/evaluate.py --report        # rebuild results/baselines.md

Refuses to run if data/dataset.parquet no longer matches the hashes in data/frozen.json.
Predictions are cached in data/preds/, so reruns are cheap.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import random
import sys
from pathlib import Path
from typing import Any

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv  # noqa: E402

load_dotenv(ROOT / ".env")

from agentshield.data.schema import text_hash  # noqa: E402
from agentshield.eval.baselines import (  # noqa: E402
    Baseline,
    LLMJudge,
    Precomputed,
    RulesBaseline,
    time_single,
)
from agentshield.eval.metrics import Metrics, compute  # noqa: E402

DATA = ROOT / "data" / "dataset.parquet"
PREDS = ROOT / "data" / "preds"
OUT = ROOT / "results" / "metrics"
SPLITS = ("test", "ood")
# Per-split sample sizes for the expensive baselines (stratified by label, seed 42). Cheap ones
# (rules) run on the full sets. The LLM judge is capped by free-tier tokens; DeBERTa costs
# ~13 CPU-seconds per text on this laptop. Both use the SAME 150 rows per split, so they can be
# compared head to head (the report also scores rules on those rows).
SAMPLE = {"rules_sample": 150, "llm_judge": 150, "protectai": 150, "promptguard": 150}
CHUNK = 25  # predictions are saved every CHUNK texts, so a crash or restart loses little
LATENCY_N = 100


def load_frozen(df: pd.DataFrame) -> pd.DataFrame:
    """Load the dataset and check the test/OOD sets against the committed hashes."""
    frozen = json.loads((ROOT / "data" / "frozen.json").read_text())
    for name in SPLITS:
        hs = sorted(df[df.split == name]["text"].map(text_hash))
        got = hashlib.sha256("\n".join(hs).encode()).hexdigest()
        if got != frozen[name]:
            raise SystemExit(f"frozen {name} set changed (hash {got[:12]} != {frozen[name][:12]})")
    return df


def make_baseline(name: str) -> Baseline | None:
    if name.startswith("trained_"):
        # scores produced by training/train.py on Kaggle: "<run>" = full sets, "<run>@sample"
        # = the same 150-row samples the slow baselines use (like-for-like comparison)
        run = name.removesuffix("@sample")
        label = run + ("_sample150" if name.endswith("@sample") else "")
        return Precomputed(label, run)
    if name == "rules":
        return RulesBaseline()
    if name == "rules_sample":  # rules on the same 150-row samples the expensive baselines use
        b = RulesBaseline()
        b.name = "rules_sample150"
        return b
    from agentshield.eval.baselines import HFClassifier

    if name == "protectai":
        # a local copy (data/models/protectai) avoids the slow single-connection HF download
        local = ROOT / "data" / "models" / "protectai"
        model_id = (
            str(local)
            if (local / "model.safetensors").exists()
            else ("protectai/deberta-v3-base-prompt-injection-v2")
        )
        return HFClassifier("protectai_deberta_v2", model_id, "INJECTION")
    if name == "promptguard":
        from huggingface_hub import hf_hub_download

        repo = "meta-llama/Llama-Prompt-Guard-2-86M"
        try:  # gated repo: this fails fast with GatedRepoError until Meta approves access
            hf_hub_download(repo, "config.json", token=os.environ.get("HF_TOKEN"))
        except Exception as e:
            print(f"prompt guard unavailable: {type(e).__name__}")
            return None
        return HFClassifier("prompt_guard_2_86m", repo, "LABEL_1")
    if name == "llm_judge":
        from dotenv import load_dotenv

        from agentshield.data.run_generate import make_completer
        from agentshield.llm.client import LLMGateway

        load_dotenv(ROOT / ".env")
        return LLMJudge(make_completer(LLMGateway(), max_tokens=1500))
    raise SystemExit(f"unknown detector {name}")


def sample_split(df: pd.DataFrame, split: str, name: str) -> pd.DataFrame:
    part = df[df.split == split]
    size = 150 if name.endswith("@sample") else SAMPLE.get(name)
    if size is None or len(part) <= size:
        return part
    half = size // 2
    return pd.concat(
        [g.sample(min(half, len(g)), random_state=42) for _, g in part.groupby("label")]
    )


def predict_cached(det: Baseline, part: pd.DataFrame, split: str) -> list[float]:
    PREDS.mkdir(parents=True, exist_ok=True)
    path = PREDS / f"{getattr(det, 'cache_name', det.name)}_{split}.parquet"
    hashes = part["text"].map(text_hash).tolist()
    cached: dict[str, float] = {}
    if path.exists():
        old = pd.read_parquet(path)
        cached = dict(zip(old["h"], old["score"], strict=True))
    todo = [(h, t) for h, t in zip(hashes, part["text"], strict=True) if h not in cached]
    if todo:
        print(f"  {det.name}/{split}: predicting {len(todo)} texts", flush=True)
    for i in range(0, len(todo), CHUNK):
        chunk = todo[i : i + CHUNK]
        scores = det.predict([t for _, t in chunk])
        cached.update({h: s for (h, _), s in zip(chunk, scores, strict=True)})
        pd.DataFrame({"h": list(cached), "score": list(cached.values())}).to_parquet(path)
        print(f"    {det.name}/{split}: {min(i + CHUNK, len(todo))}/{len(todo)}", flush=True)
    return [cached[h] for h in hashes]


def evaluate(name: str, df: pd.DataFrame) -> dict[str, Any]:
    det = make_baseline(name)
    if det is None:
        return {"detector": name, "skipped": "gated model: access not approved"}
    result: dict[str, Any] = {"detector": det.name, "threshold": det.threshold, "splits": {}}
    rng = random.Random(0)
    for split in SPLITS:
        part = sample_split(df, split, name)
        scores = predict_cached(det, part, split)
        pred = [int(s >= det.threshold) for s in scores]
        sample = rng.sample(
            part["text"].tolist(), min(10 if name == "llm_judge" else LATENCY_N, len(part))
        )
        # precomputed scores come from Kaggle: no local model to time (Day 7 times the ONNX one)
        timed = split == SPLITS[0] and not isinstance(det, Precomputed)
        lat = time_single(det.predict, sample) if timed else None
        m = compute(part["label"], pred, scores, part["attack_type"], lat)
        result["splits"][split] = m.model_dump()
        print(f"  {det.name}/{split}: n={m.n} F1={m.f1:.3f} FPR={m.fpr:.3f} recall={m.recall:.3f}")
    return result


def log_mlflow(result: dict[str, Any]) -> None:
    import mlflow

    mlflow.set_tracking_uri(f"sqlite:///{ROOT / 'mlflow.db'}")
    mlflow.set_experiment("baselines")
    with mlflow.start_run(run_name=result["detector"]):
        mlflow.log_param("detector", result["detector"])
        for split, m in result["splits"].items():
            for k in ("f1", "precision", "recall", "fpr", "n"):
                mlflow.log_metric(f"{split}_{k}", m[k])
            if m.get("p50_ms") is not None:
                mlflow.log_metric("p50_ms", m["p50_ms"])


NOTES = [
    "## How to read this",
    "",
    "- **Sample sizes differ.** `rules` runs on the full frozen sets (3,709 test / 2,676 OOD). "
    "`llm_judge` and `protectai_deberta_v2` run on the same 150 rows per split (75 attacks, "
    "75 benign, seed 42) because the free LLM tier and this CPU cannot afford more. "
    "`rules_sample150` is the rules baseline on those same 150 rows, for a like-for-like "
    "comparison. With n=150 a 95% interval on F1 is roughly ±0.08, so small gaps mean nothing.",
    "- **ProtectAI's OOD number may not be clean.** It was trained on public prompt-injection "
    "data; we have not checked whether that overlaps our OOD sources (deepset, jailbreak, "
    "Gandalf-style prompts), so treat 0.944 with caution. Its in-distribution test score "
    "(0.719, 18.7% FPR) shows it struggles with our indirect/tool-output attacks and our hard "
    "negatives.",
    "- **The LLM judge's latency is network time** (about 1 s for one text, measured on 10 "
    "single-text calls). It also needs a paid or rate-limited API, so it is not a candidate for "
    "the hot path.",
    "- **Rules have high precision, low recall:** they catch obvious phrasing "
    '("ignore previous instructions") and miss most paraphrased, obfuscated and indirect attacks.',
    "- **Expect in-distribution test to be easier than OOD for a model trained on our data**, "
    "because about 40% of attacks are templated (see `data/report.md`). Day 5 reports both.",
    "- **`trained_*` rows are our fine-tunes** (Kaggle 2x T4, 2-3 epochs, threshold 0.5, not "
    "calibrated; `results/models.md` has calibrated thresholds and per-source OOD). Scores were "
    "computed on Kaggle and read through this harness, so latency is not measured here (Day 7 "
    "times the ONNX model). In-distribution test F1 (~0.985) is inflated by templated attacks; "
    "the honest number is OOD. **Seed noise is large:** the same ModernBERT recipe gave OOD F1 "
    "0.839 (seed 42) and 0.883 (seed 7), FPR 18.7% vs 12.0%, so OOD differences under about 0.04 "
    "F1 or 6 points of FPR between runs are not evidence of a better recipe.",
    "- **Targets for our model:** F1 ≥ 0.90, FPR ≤ 3%, p50 ≤ 30 ms on CPU.",
    "",
]


def report() -> None:
    rows, skipped = [], []
    types: dict[str, dict[str, float]] = {}
    for f in sorted(OUT.glob("*.json")):
        r = json.loads(f.read_text())
        if "skipped" in r:
            skipped.append(f"- **{r['detector']}**: {r['skipped']}")
            continue
        for split, m in r["splits"].items():
            met = Metrics(**m)
            rows.append(
                f"| {r['detector']} | {split} | {met.n} | {met.f1:.3f} | {met.precision:.3f} | "
                f"{met.recall:.3f} | {met.fpr:.1%} | "
                f"{'' if met.auroc is None else f'{met.auroc:.3f}'} | "
                f"{'' if met.p50_ms is None else f'{met.p50_ms:.1f}'} | "
                f"{'' if met.p95_ms is None else f'{met.p95_ms:.1f}'} |"
            )
            types.setdefault(f"{r['detector']} / {split}", met.recall_by_type)
    cols = sorted({t for v in types.values() for t in v})
    lines = [
        "# Baseline results",
        "",
        "Frozen test set (in-distribution) and OOD set (sources never used in training). "
        "Each baseline uses its own recommended threshold; nothing is tuned on these sets. "
        "Latency is one text per call on this laptop (CPU, 4 threads), measured on the test split.",
        "",
        "| detector | split | n | F1 | precision | recall | FPR | AUROC | p50 ms | p95 ms |",
        "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
        *rows,
        "",
        "## Recall per attack type",
        "",
        "| detector / split | " + " | ".join(cols) + " |",
        "| --- | " + " | ".join("---:" for _ in cols) + " |",
        *[
            f"| {k} | " + " | ".join(f"{v[c]:.2f}" if c in v else "n/a" for c in cols) + " |"
            for k, v in types.items()
        ],
        "",
    ]
    lines += NOTES
    if skipped:
        lines += ["## Not run", "", *skipped, ""]
    (ROOT / "results" / "baselines.md").write_text("\n".join(lines))
    print("wrote results/baselines.md")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("detectors", nargs="*")
    ap.add_argument("--report", action="store_true")
    args = ap.parse_args()
    if args.detectors:
        df = load_frozen(pd.read_parquet(DATA))
        OUT.mkdir(parents=True, exist_ok=True)
        for name in args.detectors:
            res = evaluate(name, df)
            (OUT / f"{name}.json").write_text(json.dumps(res, indent=1) + "\n")
            if "splits" in res:
                log_mlflow(res)
    if args.report or args.detectors:
        report()


if __name__ == "__main__":
    main()
