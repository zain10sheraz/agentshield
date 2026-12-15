# Day 17: a v3 round, and a result I did not ship

## What we built
* `agentshield/data/v3/surfaces.py`: seven "surface" families (chat-template examples, code comments,
  image and link markdown, URL parameters, alt text, call syntax, padding in a long text), each as a
  harmless and a malicious generator, wrapped in the same carriers. Variants of every family are held out.
* `agentshield/data/v3/extend.py`: dataset v3 (64,066 rows; frozen test/OOD unchanged; every training
  row that is a near-copy of the evaluation pool dropped).
* Four newer fresh techniques in `agentshield/data/v2/fresh.py` (table cell, changelog, FAQ, quoted
  thread), none trained on by anyone.
* ADR 0013 with **ship criteria written before training**, then guard v3 (same recipe and seed as v2),
  INT8 export, and the evaluation chain.

## Why this design
The fresh search (ADR 0012) showed v2 learned surface shortcuts. The cure is data where the surface
is identical on both sides and only the content differs. The criteria were fixed first so that I could
not talk myself into shipping after seeing the numbers.

## The result
v3 is much better on the problem it targeted (clearly harmless twins flagged 61% to 21%, harmless
text on held-out surface variants 23-28% to 0.5%) and better on frozen OOD F1 (0.939 vs 0.927). It
failed two criteria: OOD false positives 5.5% against a 5% limit (7 rows of 800), and attacks caught in
held-out languages 89% against 99% (the persona/language challenge set). So it is **not shipped**; v2
stays. Details and the trade-off: ADR 0013.

## How to reproduce
```
uv run python -m agentshield.data.v3.extend
set -a; source .env; set +a
uv run python training/kaggle_run.py data v4 && uv run python training/kaggle_run.py push deberta_v3_small_v3
uv run python training/kaggle_run.py pull deberta_v3_small_v3
uv run python training/export_onnx.py deberta_v3_small_v3 && uv run python training/quantize.py deberta_v3_small_v3
uv run python training/score_onnx.py deberta_v3_small_v3 --splits test ood --sample 800
uv run python training/int8_compare_v3.py 800 && uv run python training/compare_v3.py \
  data/onnx/deberta_v3_small_v1 data/onnx/deberta_v3_small_v2 data/onnx/deberta_v3_small_v3
uv run python -m agentshield.data.v2.fresh --set all --versions v0 v1 v2 v3 --report results/fresh_adaptive_v3.md
```

## Trade-off
Held-out languages: v2's 98.7% recall there came partly from flagging foreign text in general (27.5%
of harmless foreign text flagged). Removing the shortcut cost recall. You cannot read "recall on
held-out languages" without the false-alarm rate on the same text.

## Two likely interview questions
1. **You built a better model and did not publish it. Why?** I wrote six criteria before training. It
   failed two, narrowly. Moving the bar after the fact is the move the criteria exist to prevent, and
   the held-out challenge sets stop being held out the moment I tune on them. The honest output is the
   table and the decision recorded for the owner, not a published model with a flattering story.
2. **How do you know a fix generalised and did not just memorise?** Three layers: variants of each
   family held out of training (harmless text flagged 0.5% on them), techniques with no analog in the
   data (twins flagged 44% to 19%), and the frozen real-world OOD set. The weak spot that remains
   (badge images with query strings, flagged 57%) shows the fix is not complete.
