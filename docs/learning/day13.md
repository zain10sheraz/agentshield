# Day 13: attacking my own model, then fixing it

## What we built
* An **adaptive search** (`agentshield/data/v1/`): thousands of generated attacks and harmless agent
  texts, all scored with the real detector, to see where v0 is weak.
* **Dataset v1**: v0 plus ~10k rows aimed at those weak spots, with two never-trained **challenge
  sets** (one in trained styles, one in held-out styles).
* **Guard v1**: same model and recipe, new data; INT8-quantized, calibrated, published to Hugging Face
  as a new revision, and pinned in the CI gate.

## Why this design
The search showed the real problem was not attacks (8% evade) but **false alarms** (26% of harmless
agent text flagged). A firewall that blocks normal work gets switched off, so benign coverage matters
as much as attack coverage. Holding out whole *styles* (carriers, languages, text families) tells us
whether the fix generalises or just memorises the generator.

Concept: an **adaptive attack** is written knowing how the defender works. Ours is black-box (we only
see scores), which is what a real attacker with API access can do.

## Result that matters
In the end-to-end benchmark (a real LLM agent, 48 attacks, 18 benign tasks, one seed) AgentShield
cuts attack success from 44% to 0% (95% CI 0-7%). With v0 the agent could finish only 33% of its harmless
tasks (the firewall was in the way); with v1 it finishes 83%, the same as with no firewall.

## Trade-off
Generated data is cheap, reproducible and safe, but templated: v1 learns *styles*, so numbers on the
generator-made challenge sets overstate real-world gains. We say so in the model card and rely on
independent checks (benchmark text, frozen real rows) for the claims. Result: benign tasks wrongly
stopped 33% -> 4% on the benchmark, but the public OOD false-positive rate stayed near 19%.

## Interview questions
1. **How do you know your improvement is real and not overfitting to your generator?**
   Three layers: held-out styles in the challenge set; the benchmark's own texts (not produced by
   the generators, near-copies filtered out); and the frozen real test/OOD rows, where v1 is only
   neutral. The honest answer is that the first two are partly in my own style, so the frozen rows
   are the conservative reading.
2. **Why calibrate the threshold again for the INT8 model?** Quantization changes the score
   distribution (v0: 0.266 INT8 vs 0.019 PyTorch), so a threshold chosen on PyTorch scores would give
   the wrong false-positive rate. Calibrate on the model you ship, on validation data, never on test.
