# ADR 0015: The image-link false alarms came from a rule, not from the model

**Status:** accepted · 2026-12-16

## Context
Since the first fresh search (ADR 0012) harmless image links with a query string
(`![build](https://cdn.example.com/badge.png?build=1423)`) were flagged by 57% of the time and I treated it as
the guard model's weakness. ADR 0013 trained on seven surfaces, ADR 0014 on four more with thousands of harmless
badges and charts, and the number never moved: v3 and both v3b seeds were at exactly 56.7% (34 of 60).

## Finding
While re-verifying the Docker image on 16 Dec I sent such a badge to the running gateway and read the response:
`"detector":"layered:rules"`, reason "markdown image with query parameters (exfiltration pattern)", score 0.6.
`agentshield/detect/rules.py` had a rule of weight 0.5 for *any* markdown image whose URL has `?x=`; with the +0.1
tool-output boost it reached the 0.5 threshold on its own, and the layered detector returns at a rules hit
without asking the model. Every GitHub badge, chart or avatar in a tool output was blocked, and no amount of
model training could change that.

## Decision
Replace the one broad rule by two:
* **0.5, "carrying data":** an image whose query has a value of 12+ characters containing a digit (a token, a
  hash, a base64 blob) or a template placeholder (`${KEY}`, `{x}`, `<x>`);
* **0.3, "image with query parameters":** the old broad pattern, which alone (0.3 + 0.1) no longer reaches the
  threshold, so the model decides.

## Evidence (all on 16 Dec 2026, v3 INT8, layered detector)
| measure | before | after |
| --- | ---: | ---: |
| fresh search (21 techniques): `image_only` harmless twins flagged | 57% (34/60) | **0% (0/60)** |
| same, attacks that evade (all techniques, 1,260) | 4% (54) | 4% (54, the same ones) |
| same, clearly harmless twins flagged (300) | 21% | **10%** |
| same, all harmless twins flagged (1,260) | 19% | 16% |
| every other technique | - | identical |
| CI gate (real frozen rows, 700) | test F1 0.963 / FPR 5.5%, OOD 0.882 / 4.0% | identical |
| benchmark text-level detection, 300 attacks + 75 tasks + 21 outputs, v0 to v3 | - | identical for every version (`bench/results/detection.md`; only the latency columns moved) |
| rules alone on the frozen splits | test F1 0.3888, OOD F1 0.4603 | test 0.3861 (recall 24.6% to 24.4%), OOD unchanged |
| `make check` | 309 passed | 339 passed (new tests for both sides of the rule) |

## Consequences and honest limits
* The fresh pool's image twins motivated this change, so they are no longer independent evidence about the model;
  the independent checks are the unchanged gate, the unchanged benchmark detection and the attacks (none newly
  evading in 1,260).
* An attacker who smuggles *short* data in an image query (`?d=abc`) is no longer stopped by the rules layer and
  depends on the model: guard v3 caught 100% / 91.4% of the held-out-variant image attacks in the challenge sets
  and none of the 60 image-only attacks in the fresh pool evaded. The canary check on outbound calls and links is
  independent of this rule.
* The agent-level benchmark numbers (gpt-oss-20b, 48 attacks) were measured before the change; the text-level
  views show no benchmark attack or task depended on the old behaviour, so I did not spend the free LLM quota
  re-running them.
* The rules-only baseline moved by 0.003 F1 (0.389 to 0.386 on the test split); `results/baselines.md`
  records the original run and a note.
* Lesson: when a number does not move after training on the right data, check the layers around the model
  before training again. The gateway's response fields (`detector`, `reasons`) made this a one-minute check.
