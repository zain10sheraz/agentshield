"""Choose the guard threshold for your own harmless traffic.

    uv run python scripts/calibrate_threshold.py --benign my_texts.txt --target-fpr 0.01
    uv run python scripts/calibrate_threshold.py --benign logs.jsonl --model-dir /models/guard

`--benign` is a file with one harmless text per line, or JSONL with a `text` field: tool outputs,
web pages, emails, documents your agents really read (at least a few hundred; fewer cannot resolve a
1% rate). The script scores them with the guard, then prints the share flagged at each threshold
and, for comparison, the share of the attacks in our committed gate set that are still caught at
that threshold. It recommends the lowest threshold that keeps your harmless rate under the target
and tells you where to put it (`injection_threshold` in `configs/policy.yaml`).

Never put the texts you calibrate on into a public place: the script only reads them locally.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from agentshield.detect import LayeredDetector  # noqa: E402
from agentshield.eval import calibrate  # noqa: E402
from agentshield.eval.gate import load_gate_set  # noqa: E402


def read_texts(path: Path) -> list[str]:
    texts: list[str] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        if path.suffix == ".jsonl":
            try:
                texts.append(str(json.loads(line)["text"]))
            except (json.JSONDecodeError, KeyError, TypeError):
                continue
        else:
            texts.append(line)
    return texts


def scores_for(det: LayeredDetector, texts: list[str]) -> list[float]:
    out = []
    for i, text in enumerate(texts, 1):
        result = det.scan(text)
        out.append(
            1.0 if result.detector.endswith("rules") and result.is_injection else result.score
        )
        if i % 100 == 0:
            print(f"  scored {i}/{len(texts)}", file=sys.stderr)
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--benign", type=Path, required=True)
    ap.add_argument("--model-dir", default="data/models/agentshield-guard")
    ap.add_argument("--target-fpr", type=float, default=0.01)
    ap.add_argument("--gate-set", type=Path, default=ROOT / "tests/gate/gate_set.jsonl")
    ap.add_argument("--no-recall", action="store_true", help="skip the attack-recall columns")
    args = ap.parse_args()

    from agentshield.gateway.core import build_detector
    from agentshield.policy import load_policy

    det = build_detector(load_policy(), args.model_dir)
    if det.model is None:
        print("no model loaded (check --model-dir): rules alone have no threshold", file=sys.stderr)
        return 2
    harmless_texts = read_texts(args.benign)
    if not harmless_texts:
        print(f"no texts found in {args.benign}", file=sys.stderr)
        return 2
    print(f"scoring {len(harmless_texts)} of your texts ...", file=sys.stderr)
    harmless = scores_for(det, harmless_texts)

    attacks: dict[str, list[float]] = {}
    if not args.no_recall:
        rows = load_gate_set(args.gate_set)
        for split in ("test", "ood"):
            texts = [r["text"] for r in rows if r["split"] == split and r["label"] == 1]
            print(f"scoring {len(texts)} gate-set attacks ({split}) ...", file=sys.stderr)
            attacks[f"our {split} attacks"] = scores_for(det, texts)

    n = len(harmless)
    floor = calibrate.smallest_measurable_fpr(n)
    chosen = calibrate.threshold_for_fpr(harmless, args.target_fpr)
    print(f"\n{n} harmless texts of yours; the model's own threshold is {det.model.threshold}.\n")
    print("\n".join(calibrate.table(harmless, attacks, [*calibrate.DEFAULT_GRID, chosen])))
    print(
        f"\nLowest threshold keeping your harmless rate at or under {args.target_fpr:.1%}: "
        f"**{chosen}** ({100 * calibrate.rate_at(harmless, chosen):.1f}% of your texts flagged)."
    )
    if floor > args.target_fpr:
        print(
            f"Warning: with {n} texts one false alarm is already {floor:.1%}; bring more texts "
            "before trusting this threshold.",
            file=sys.stderr,
        )
    print(f"\nTo use it: set `injection_threshold: {chosen}` in configs/policy.yaml and restart.")
    print(
        "Check it again after you change the model or the kind of texts your agents read: a "
        "threshold from one distribution does not carry over to another."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
