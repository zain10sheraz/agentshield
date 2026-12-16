# Day 18: a plan with numbers fixed in advance, and what it taught

## What we built
A third model round (v3b) run exactly as ADR 0014 wrote it the day before: a new held-out language set
(Swedish, Vietnamese, Arabic), a fresh-search round of four new techniques, a dataset of 70,551 rows with nine more
training languages and four more surface families, two training seeds in parallel on Kaggle, and a script
(`training/compare_v3b.py`) that applies the eight pre-registered criteria mechanically. Both seeds failed, so
nothing shipped. The by-product that mattered: while re-checking the Docker image I found that the harmless
image links the guard "kept flagging" were blocked by a *rule*, not by the model. Narrowing the rule took
those false alarms from 57% to 0% without touching the model.

## Why this design
* **Criteria before data, evaluator as code.** A threshold written after seeing results is a story; written
  before, it is a test. `compare_v3b.py` takes the numbers from files and prints pass or fail, so I could not
  argue myself into a pass. (It had one bug, an inverted rate; the bug was in my reading of "evasion", not in a
  threshold, and I disclosed it in the ADR.)
* **Two seeds.** One run cannot tell a better recipe from a lucky seed. The two seeds of the same recipe differed by
  54 points on Arabic recall and by 23 points on padding evasion, which also means the earlier single-seed
  comparisons (v1, v2, v3) deserve less trust than I gave them.
* **A new held-out set after the old one became training.** Polish, Turkish and Indonesian stopped being held
  out the moment they entered training, so claiming "generalises to new languages" needed new languages.

## Trade-off
Rejecting v3b cost a day and left v3's weak spots (Vietnamese and Arabic attacks, table cells) in place. Shipping
it would have improved one headline (new-language recall for one seed) and worsened OOD false positives and the
harmless-twin rate. A decision rule that you do not bend is only useful if you accept that it will sometimes say
"no" after you have done a lot of work.

## Two likely interview questions
1. **Your best result today came from an accident. How do you make that systematic?** The accident was reading
   the gateway's response fields (`detector`, `reasons`) for one badge. The systematic version: when a metric does
   not move after a data fix, log which layer produced each decision before training again. A layered
   system's end-to-end number hides which layer is responsible; the decision record shows it. I added the
   finding to the ADR and a unit test for both sides of the rule.
2. **How do you know the rule change did not open a hole?** Four checks that do not depend on the pool that
   motivated it: the CI gate on 700 real frozen rows is identical to the digit, text-level detection on all
   300 benchmark attacks and 96 harmless texts is identical for every model version, rules alone moved by 0.003 F1,
   and none of the 1,260 fresh attacks newly evades. The remaining risk is an attacker smuggling a very short
   value in an image URL; then only the model decides, and it caught 100% / 91% of the image attacks in the
   challenge sets.

## What I would do next (not done)
Error analysis on the table-cell and FAQ twins (is it a rule there too? the model? the carrier?), and a
five-seed run of v3 itself to know how lucky its 21% was.
