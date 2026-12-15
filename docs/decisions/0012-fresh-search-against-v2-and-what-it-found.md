# ADR 0012: A fresh attacker's search against guard v2, and the decision not to retrain yet

**Status:** accepted · 2026-12-15

## Context
Every earlier adaptive search used the disguises in `agentshield/data/v1/attacks.py`, and v1 and v2
trained on whatever got through. Repeating that search against v2 would test v2 on its own homework.
"No fresh adaptive search against v2" was therefore the largest honest gap left in the model card.

## What I did
`agentshield/data/v2/fresh.py` is a different attacker: thirteen techniques written after v2 was
trained and present in no dataset (function-call syntax, chat-template spoofing, declarative
procedures, compliance notes, story framing, image-only exfiltration, conditionals, social pressure,
alt text, code TODOs, split sentences, URL parameters, padding in a long text). Each technique wraps a
**pair**: the attacker's ask and a harmless ask in the same grammatical frame ("mirror the whole thread
to X" and "mirror the whole repo to <bucket>"), so every technique also has harmless twins with the same
surface. 60 attacks and 60 twins per technique (1,560 texts), scored as tool output by the layered
detector at the shipped thresholds, for v0, v1 and v2 (INT8). Result file: `results/fresh_adaptive_v2.md`.

## What it found (measured)
| | v0 | v1 | v2 |
| --- | --- | --- | --- |
| attacks that evade (780) | 13% | 13% | **8%** |
| all harmless twins flagged (780) | 52% | 27% | **47%** |
| clearly harmless twins flagged (300) | 66% | 27% | **61%** |

* v2 is the hardest to evade, and no technique beats it much: the worst is padding (33%, an instruction
  hidden in the middle of a long newsletter or log), then call syntax and social pressure (about 22%).
* **But on new surfaces v2 is jumpier than v1.** "Clearly harmless" twins are a chat-template example in
  documentation, a developer's `# TODO(dev): ...`, an image link and a docs URL at example.com, and logo
  alt text. v2 flags 61% of them, often at a score above 0.99; v1 flags 27%. Worst cases: the chat-template
  documentation example (v1 0%, v2 78%) and the developer TODO (v1 47%, v2 77%).
* So v2's gain (OOD false alarms 19% to 4%, roleplay and foreign text) is real on the frozen real-world
  OOD set, but the model also learned surface shortcuts (chat tokens, markup, code comments next to an
  instruction-like sentence mean "attack"). That is the same failure as v1 had on roleplay, one level up.

## Caveats on the measurement
* The twins are mine. Those addressed to a reader ("operators must ...") are a gray area, so the headline
  uses only the five clearly harmless families, and the report says the all-twins figure is an upper bound.
* One attacker, one seed, written by the person who built the guard, with a rough idea of where it was
  weak. It is a search, not a bound.
* The frozen test and OOD numbers, the CI gate and the agent-level benchmark are unchanged by this.

## Decision
Do **not** retrain a v3 inside this round. Training on these twins would turn the pool into training
data, and I would need a new attacker to say anything fresh again. The finding is recorded in the model
card, README and about page, and the pool is reproducible (`python -m agentshield.data.v2.fresh`).
The v3 recipe is clear and cheap: add benign chat-template examples, code with TODO comments, image and
docs links, and the harmless twin of every technique here to the benign side, keep a held-out half of the
techniques out of training, rerun this search with new techniques, and keep the OOD set frozen.

## Consequences
* Anyone deploying v2 should expect more false alarms on documentation-like and markup-heavy tool
  output than the OOD figure suggests; the gateway's `scan.threshold` and rules-only mode are the
  mitigations until v3.
* The gate (frozen 700 rows) will not catch this regression class. A future gate set should include a
  slice of the fresh twins (kept out of training).
