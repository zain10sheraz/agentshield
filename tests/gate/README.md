# Gate set

`gate_set.jsonl` (700 rows) is the sample the CI model gate scores. `training/make_gate_set.py`
draws it deterministically (seed 7) from the **frozen** test and OOD splits: 200 attacks and 200
benign texts from test, 150 and 150 from OOD, spread over sources. Share-alike sources (dolly,
squad_wikipedia) are left out.

Rows come from the public sources in `data/SOURCES.md` (Apache-2.0: deepset, jackhhao, neuralchemy,
promptshield; MIT: lakera_gandalf, llmail-inject; CC-BY-4.0: alpaca-cleaned, attribution above) and
from our own template and LLM-generated rows. The gate set is for evaluation only, never training.

Do not edit it by hand. Rebuilding it changes the baseline (`results/gate_baseline.json`), so
that is a reviewed change: `uv run python training/make_gate_set.py` then
`uv run python training/gate.py --update-baseline`.
