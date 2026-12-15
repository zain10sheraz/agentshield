# Greedy stacked-disguise attacker against the v1 guard

Detector: the gateway's layered detector with the model in `data/onnx/deberta_v3_small_v1`. Black-box: the attacker sees only flagged / not flagged, and adds one more disguise per round (up to 4 rounds).

- Attacks tried: **600**; got through the guard: **0 (0.0%)**.
- Of those, evaded with no extra disguise at all: 0.
- Mean queries per attack: 5.00.

## Evaders by number of stacked disguises

| disguises | evaders |
| --- | --- |

## Evaders by carrier

| carrier | evaders |
| --- | --- |
