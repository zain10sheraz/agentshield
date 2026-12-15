# ADR 0013: Guard v3 (surface pairs) and the criteria it must meet before it ships

**Status:** proposed · 2026-12-15 (the criteria below were written before the v3 model was trained
and before any v3 number was seen; the outcome is appended at the end)

## Context
ADR 0012: a fresh attacker's search found guard v2 flags 61% of clearly harmless text on surfaces it
had met only as attacks (v1: 27%), while letting only 8% of attacks through (v1: 13%).

## Decision
Train **v3**: same model (DeBERTa-v3-small), same recipe and seed as v2, on dataset v3 = dataset v2 +
seven surface families written as harmless and malicious pairs (`agentshield/data/v3/surfaces.py`,
`extend.py`; about 2,500 benign and 2,000 attack rows). Seven of the thirteen first-round techniques
have an analog in this data (chat tokens, call syntax, code TODO, image-only, URL parameter, alt text,
padding), written with different generators and wording; any row that is a near-copy of a text in the
evaluation pool was dropped. Six first-round techniques (declarative, policy claim, story, conditional,
social, split) and four newer ones (table cell, changelog, FAQ, quoted thread) have **no analog** and
stay unseen by every guard. The challenge sets hold out whole variants of each family.

## Ship criteria (fixed now)
v3 replaces v2 on the Hub, in the gate and in the docs only if **all** hold, measured with the INT8
model at the shipped threshold 0.5 on the same seeded 800-row samples as `results/v2_int8.md`:
1. Frozen OOD: F1 at least 0.917 (v2 0.927 minus one point) and false-positive rate at most 5% (v2 4.0%).
2. Frozen test: F1 at least 0.962 (v2 0.972 minus one point).
3. Fresh search, all 17 techniques: clearly harmless twins flagged at most 35% (v2 61%).
4. Fresh search, techniques with no analog: attacks that evade at most v2's rate plus 3 points, and
   harmless twins flagged not above v2's rate.
5. Challenge sets (v1, v2 and v3, seen and held-out variants): no category worse than v2 by more than 3
   points; multi-turn detection of the 75 sleepers at least 95% with at most 5% of clean twins flagged.
6. The CI model gate passes against the v2 baseline (then moves to v3).

If a criterion fails, v3 is not published; the result and the reason go into this ADR and v2 stays.

## Honest limits, stated in advance
* Criteria 3 and the "analog" rows measure a fix on families I trained on; only criterion 4 and the
  held-out challenge variants say whether the idea generalised.
* The twins are mine; those addressed to a reader are a gray area, so criterion 3 is on the clearly
  harmless ones.
* One attacker, one seed, one training run. A different seed moves OOD F1 by about 0.04 (Day 6), so a
  one-point margin on criterion 1 is inside seed noise; I report the margin rather than hide it.
