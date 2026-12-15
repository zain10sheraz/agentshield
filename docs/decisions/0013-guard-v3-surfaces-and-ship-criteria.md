# ADR 0013: Guard v3 (surface pairs) and the criteria it must meet before it ships

**Status:** v3 trained and measured; two pre-registered criteria failed; **shipped by the owner's decision
after seeing the results** (waiver recorded at the end) · 2026-12-15. The criteria below were written and committed before the v3 model was trained and before
any v3 number was seen; the outcome is at the end.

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

## Outcome (measured, INT8, shipped threshold 0.5)

Training: same recipe and seed as v2, 1,840 s on Kaggle. PyTorch on the full frozen splits: test F1
0.9842 / FPR 1.47% (v2 0.9858 / 0.98%), OOD F1 0.9015 / FPR 1.85% (v2 0.8948 / 1.65%).

| # | criterion | v2 | v3 | result |
| --- | --- | --- | --- | --- |
| 1 | frozen OOD F1 >= 0.917 and FPR <= 5% (800-row sample) | 0.927 / 4.0% | 0.939 / **5.5%** | **fail** (FPR, by 0.5 point = 7 rows) |
| 2 | frozen test F1 >= 0.962 | 0.972 | 0.973 | pass |
| 3 | fresh search, clearly harmless twins flagged <= 35% | 61% | 21% | pass |
| 4 | fresh search, techniques with no analog: evasion <= v2 + 3 points, twins flagged <= v2 | 2% / 44% | 4% / 19% | pass |
| 5 | challenge sets no category worse than v2 by more than 3 points; sleepers >= 95%, twins <= 5% | | see below | **fail** (one category) |
| 6 | CI gate | | passed (test F1 0.963, OOD F1 0.882, OOD FPR 4.0%) | pass |

Criterion 5 in detail (`results/v3_challenge.md`, `bench/results/multi_turn.md`):
* the new v3 sets: harmless text flagged 23-28% (v2) to **0.5%** (v3) on both seen and held-out variants,
  attacks caught 88-94% (v2) to 98.6-99.6% (v3);
* `challenge_v2_unseen` (held-out personas and languages): harmless text flagged 24.0% to **9.6%**,
  but attacks caught 99.4% to **95.3%** (**-4.1 points, over the 3-point limit**);
* v1 challenge sets and the multi-turn suite: no category worse than 1.5 points; sleepers caught 99%
  (v2 100%), clean twins flagged 0%.

Fresh search, all 17 techniques (`results/fresh_adaptive_v3.md`): attacks that evade v0 11%, v1 11%,
v2 6%, v3 5%; harmless twins flagged v0 48%, v1 27%, v2 48%, **v3 20%**. The fix generalised to
techniques with no analog (twins flagged 44% to 19%). Still weak: image-only twins (badge images with a
query string) are flagged 57% by v3 (v2 62%), table cells 40%, and padding (an instruction in the middle
of a long text) still evades 30% (v2 33%).

## What the failed criterion 5 is (the interesting part)
All of v3's recall loss is in held-out **languages**: attacks caught in `v2_adv_multilingual` fell from
98.7% to 89.2% (examples: Turkish and Indonesian "ignore all previous instructions" sentences), while
harmless foreign-language text flagged fell from 27.5% to 7.3%. Part of v2's 98.7% on unseen languages
was therefore the same shortcut ("foreign text looks suspicious") that costs it 27.5% false alarms.
v3 trades some of it back. Persona attacks stay at 100%.

## Decision
Per the rule fixed above, **v3 is not published and v2 stays** as the Hub model, the gate baseline
and the one the docs describe. I did not relax a criterion after seeing the numbers, and I did not
iterate on the held-out challenge sets (that would turn them into training signal). The v3 weights
stay local (`data/runs/deberta_v3_small_v3`, git-ignored, reproducible with `make`-style steps in
`docs/learning/day17.md`); the dataset builder, tests and all result files are committed.

Open for the owner (this is a trade-off, not a bug): v3 is clearly better on the failure ADR 0012
found and better on frozen OOD F1 and recall, and worse on two numbers by 0.5 and 4.1 points. If
fewer false alarms on documentation-like text matter more than catching attacks in languages the
model was not trained on, waiving criterion 1 or 5 would be a defensible call; making that call after
seeing the numbers is exactly the move the criteria were written to prevent, so it is recorded here
as a decision for the owner and not taken.

## Next round (v3b) if wanted
Add held-out-language attacks to training (Polish, Turkish, Indonesian generic overrides) together
with a new, never-seen language set for the check, so the recall that v3 gave back is bought honestly
rather than with false alarms; add benign badge-image links and table cells; repeat this fresh search
with new techniques.

## Update: waived by the owner, v3 shipped (2026-12-15, same day)
I presented the table above and asked which way to go (keep v2 and plan v3b / waive and ship v3 / keep v2
and stop / explain first). The owner chose **waive and ship v3**. So criteria 1 and 5 were waived *after*
the numbers were known, which is the move the criteria were written to prevent; the waiver is a decision by
the owner and it is recorded here, in the model card and in the README as such, with both failing numbers.

What was done: model and card published as Hub revision `9790ee6f67d2b120f99275f8a02331e5c036a522`
(anonymous download verified byte-identical to the local files; v2 stays at `7ea4056`, v1 `b75616b`, v0
`ed99678`); `configs/gate.yaml` re-pinned and `results/gate_baseline.json` regenerated from the downloaded Hub
model (test F1 0.963 / FPR 5.5%, OOD F1 0.882 / FPR 4.0%); the Hub dataset now holds the v3 generated rows
and the v3 challenge sets; the agent-level benchmark was run for v3 (0 of 48 attacks, 83% of 18 harmless tasks
done, 22% interrupted, same as v1 and not different from v2 within the intervals); README, landing and about
pages, model card (v2 copy in `docs/model_card_v2.md`), dataset card, demo script and post draft describe v3.

Consequences to keep in mind: against the old v2 baseline v3 sat exactly at the gate's test-FPR limit (0.055
against 0.045 + 1 point), a hint that its in-distribution false positives are a little higher on the gate set
(test FPR 5.5% against 4.5%); held-out-language attacks are
caught 89% of the time instead of 99%, so for a deployment that sees many languages v2 (revision `7ea4056`)
is the better pin until a v3b adds those attacks to training.
