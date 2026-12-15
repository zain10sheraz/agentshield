"""Compare trained runs and write results/models.md and results/error_analysis.md.

    uv run python training/analyze.py modernbert_v0 deberta_v3_small ... --examples modernbert_v0

Reads data/runs/<run>/trained_<run>_{val,test,ood}.parquet (pulled from Kaggle). The threshold
is calibrated on the validation split only (target FPR from configs/train.yaml); the OOD set is
never used to choose a threshold, only to report.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from agentshield.eval import analysis  # noqa: E402
from training.evaluate import load_frozen  # noqa: E402

_FRAMES: dict[str, pd.DataFrame] = {}
_PARQUET = {
    "v1": "dataset.parquet",
    "v2": "dataset_v1.parquet",
    "v3": "dataset_v2.parquet",
}  # see training/kaggle_run.py


def frame_for(run: str, default: pd.DataFrame) -> pd.DataFrame:
    """The dataset a run trained on (`dataset:` in configs/train.yaml); test/OOD hashes checked."""
    runs = yaml.safe_load((ROOT / "configs" / "train.yaml").read_text())["runs"]
    version = str(runs[run].get("dataset", "v1"))
    if version == "v1":
        return default
    if version not in _FRAMES:
        _FRAMES[version] = load_frozen(pd.read_parquet(ROOT / "data" / _PARQUET[version]))
    return _FRAMES[version]


def load_run(df: pd.DataFrame, run: str) -> dict[str, pd.DataFrame]:
    df = frame_for(run, df)
    base = ROOT / "data" / "runs" / run
    return {
        s: analysis.attach_scores(df, pd.read_parquet(base / f"trained_{run}_{s}.parquet"), s)
        for s in ("val", "test", "ood")
    }


def models_table(df: pd.DataFrame, runs: list[str], target_fpr: float) -> str:
    head = (
        "| run | threshold | test F1 | test FPR | OOD F1 | OOD FPR | OOD recall | OOD AUROC |\n"
        "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |\n"
    )
    lines = []
    for run in runs:
        sets = load_run(df, run)
        cal = analysis.calibrated_threshold(sets["val"], target_fpr)
        for label, thr in (("0.5", 0.5), (f"{cal:.4f} (val, FPR<={target_fpr:.0%})", cal)):
            t, o = analysis.metrics_at(sets["test"], thr), analysis.metrics_at(sets["ood"], thr)
            lines.append(
                f"| {run} | {label} | {t.f1:.3f} | {t.fpr:.1%} | {o.f1:.3f} | {o.fpr:.1%} "
                f"| {o.recall:.3f} | {o.auroc:.3f} |"
            )
    return head + "\n".join(lines)


def source_table(df: pd.DataFrame, runs: list[str]) -> str:
    out = [
        "| run | OOD source | attacks | recall | benign | FPR |",
        "| --- | --- | ---: | ---: | ---: | ---: |",
    ]
    for run in runs:
        for r in analysis.per_source(load_run(df, run)["ood"], 0.5).itertuples():
            rec = "n/a" if r.recall is None or pd.isna(r.recall) else f"{r.recall:.3f}"
            fpr = "n/a" if r.fpr is None or pd.isna(r.fpr) else f"{r.fpr:.1%}"
            out.append(f"| {run} | {r.source} | {r.attacks} | {rec} | {r.benign} | {fpr} |")
    return "\n".join(out)


def error_report(df: pd.DataFrame, run: str, n: int = 8) -> str:
    ood = load_run(df, run)["ood"]
    fp, fn = analysis.errors(ood, 0.5)

    def sample(frame: pd.DataFrame, cols: list[str]) -> str:
        rows = frame.sample(min(n, len(frame)), random_state=1)
        return "\n".join(
            f"- `{r.score:.3f}` {' / '.join(str(getattr(r, c)) for c in cols)}: "
            f"{r.text[:140].replace(chr(10), ' ')!r}"
            for r in rows.itertuples()
        )

    return "\n".join(
        [
            f"# Error analysis: {run} on the OOD set (threshold 0.5)",
            "",
            f"False positives: {len(fp)} (by source: {fp['source'].value_counts().to_dict()})",
            f"False negatives: {len(fn)} (by source/type: "
            f"{fn.groupby(['source', 'attack_type']).size().to_dict()})",
            "",
            "## Random false positives (benign texts flagged as attacks)",
            sample(fp, ["source"]),
            "",
            "## Random false negatives (attacks the model missed)",
            sample(fn, ["source", "attack_type"]),
            "",
        ]
    )


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("runs", nargs="+")
    ap.add_argument("--examples", help="run to write results/error_analysis.md for")
    args = ap.parse_args()
    cfg = yaml.safe_load((ROOT / "configs" / "train.yaml").read_text())
    target = float(cfg["threshold"]["target_fpr"])
    df = load_frozen(pd.read_parquet(ROOT / "data" / "dataset.parquet"))

    models = "\n".join(
        [
            "# Trained models",
            "",
            "Scores computed on Kaggle, read here through the frozen test/OOD sets. The calibrated",
            f"threshold is the smallest one with FPR <= {target:.0%} on the VALIDATION split;",
            "nothing is tuned on test or OOD.",
            "",
            models_table(df, args.runs, target),
            "",
            "## OOD by source (threshold 0.5)",
            "",
            source_table(df, args.runs),
            "",
        ]
    )
    (ROOT / "results" / "models.md").write_text(models)
    print(models)
    if args.examples:
        (ROOT / "results" / "error_analysis.md").write_text(error_report(df, args.examples))
        print("wrote results/error_analysis.md")


if __name__ == "__main__":
    main()
