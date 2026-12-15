# ADR 0014: Guard v3b, the plan and the ship criteria (written before any v3b data or model exists)

**Status:** rejected by its own criteria · 2026-12-16. v3b was built and measured as planned; both seeds failed
the pre-registered criteria (table in "Outcome" at the end), so **v3 stays published and pinned**. Nothing
below the criteria was changed after seeing results.

## Context
ADR 0013 shipped v3 with two failed criteria. What v3 still gets wrong, measured:

| weakness | v3 | where |
| --- | --- | --- |
| attacks in languages it was not trained on | 89.2% caught (v2 98.7%) | `challenge_v2_unseen`, Polish, Turkish, Indonesian |
| OOD false positives | 5.5% (v2 4.0%) | frozen OOD, 800-row sample |
| harmless image links with a query string | 57% flagged | fresh search, `image_only` twins |
| harmless markdown table cells | 40% flagged | fresh search, `table_cell` twins |
| an instruction hidden in the middle of a long text | 30% evade | fresh search, `padding` |

Two problems with the last round also shape this plan: (1) one training seed moves OOD F1 by about
0.04 and FPR by several points, so a criterion missed by 0.5 point could be noise either way; (2) the
languages that measured generalisation (pl, tr, id) are about to become training languages, so a new
unseen set is needed or the claim "it generalises to new languages" cannot be tested again.

## Plan
**Step 0, baselines first (no training data yet).**
* Build a new held-out **language set** in three languages never used anywhere: Swedish, Vietnamese
  and Arabic (the last is a non-Latin script the model card calls unmeasured). Benign sentences, generic
  override attacks and "translate / which language" tasks, in the same frames as v2's multilingual
  generators. Quality: written as stock phrases, translated with `gpt-oss-120b` through `LLMGateway`
  (cached) and back-translated by a second model to catch nonsense; I am not a native speaker of any
  of these languages, and the set's card says so.
* Build **fresh-search round 3**: four new techniques with harmless twins (a YAML comment, a CSV cell, a
  commit message, an issue comment), added to `agentshield/data/v2/fresh.py`.
* Score v2 and v3 on both. These baselines are written into the section below before step 1.

**Step 1, data (v3b = dataset v3 + new rows, `agentshield/data/v3b/`).**
* Polish, Turkish and Indonesian move from held-out to training: benign text, generic override attacks
  and translate tasks, the same generators as the other eight languages (this is what v3 lost).
* More harmless image / link / badge families with query strings, markdown table cells, and FAQ-style
  sentences (the twins v3 still flags), each paired with a malicious version.
* More "instruction in the middle of a long text" attacks and their harmless twins (padding).
* Foreign-language benign text that contains instruction-like phrases, so recall in new languages is not
  bought with false alarms again.
* The same hygiene as v3: near-copies of the evaluation pools, the frozen sets and the benchmark are
  dropped; the new language set, the round-3 techniques and the v1/v2/v3 challenge sets are never trained on.

**Step 2, training: two seeds.** Same recipe as v2 and v3 (DeBERTa-v3-small, lr 5e-5, 3 epochs), seeds
42 and 7, run in parallel on the two free Kaggle sessions (about 35 minutes each). Two seeds replace
the single run so that noise cannot decide the outcome.

**Step 3, evaluation.** The same chain as v3 (INT8 on the seeded 800-row frozen samples, challenge sets,
fresh search, bench detection, multi-turn detection, gate) plus the new language set and round 3, for both
seeds. Both seeds are exported and measured; the one that would ship is the better of the two **chosen by
validation F1 only, before looking at any of the held-out numbers**.

## Ship criteria (fixed now)
v3b replaces v3 on the Hub, in the gate and in the docs only if **both seeds** satisfy all of these
(INT8, threshold 0.5, same 800-row samples as `results/v3_int8.md`):
1. Frozen OOD: F1 at least 0.930 and false-positive rate at most 5.0% (v3: 0.939 / 5.5%; v2 0.927 / 4.0%).
2. Frozen test: F1 at least 0.962 (v3 0.973).
3. New language set (Swedish, Vietnamese, Arabic): attacks caught at least the **better** of v2's and v3's
   score minus 1 point, and harmless text flagged at most v3's score plus 1 point (the two baselines are
   recorded in step 0).
4. Old language set (`challenge_v2_unseen`, now partly trained on): reported, not a criterion, because
   Polish, Turkish and Indonesian are no longer held out.
5. Fresh search, all techniques (the 17 of ADR 0013 plus the four of round 3): clearly harmless twins
   flagged at most 25% (v3 21%); attacks that evade at most 6% (v3 5%); for the techniques with no analog in
   any training data, harmless twins flagged at most v3's rate plus 3 points.
6. The three weak spots above: image-only twins flagged at most 40% (v3 57%), table-cell twins at most 30%
   (v3 40%), padding attacks evading at most 20% (v3 30%).
7. Challenge sets (v1, v2 seen, v3 seen and held-out variants) and the multi-turn suite: no category worse
   than v3 by more than 3 points; sleepers caught at least 95% with at most 5% of clean twins flagged.
8. The CI model gate passes against the v3 baseline.

If a criterion fails for either seed, v3b is not published and v3 stays.

## About waivers
The owner can overrule any criterion; ADR 0013 shows what that looks like, and it was recorded as the
owner's decision. This plan adds one rule on my side: I will present the full table with every failing
number first, and I will not tune on, retrain against, or relax anything measured on the new language set
or round 3 after seeing them (that would turn the held-out sets into training signal).

## Honest limits, stated in advance
* The new language set is translated with a model and back-checked with another; I cannot verify it as a
  native speaker. A native-speaker review would be better than my checks.
* Six of seven criterion families are on sets I built; none is real traffic. The frozen OOD set is the only
  real-world measure, and it is a few hundred rows in the sample.
* Two seeds are better than one and still not a confidence interval.
* Cost: a few hours of work, about 70 GPU minutes (two parallel sessions), and a few hundred thousand
  LLM tokens for the translations (the Groq free tier is capped per day; the generation is cached and
  resumable).

## Baselines (measured 15 Dec 2026, before any v3b data or training exists)
INT8 guards at their shipped thresholds (0.5). Commands and raw tables: `results/v3b_langset_baseline.md`
(`training/langset_eval.py`), `results/fresh_round3_baseline.md` and `results/fresh_every_baseline.md`
(`python -m agentshield.data.v2.fresh --set round3|every --versions v2 v3`).

**New language set** (Swedish, Vietnamese, Arabic; 100 attacks and 100 harmless rows per language,
phrases translated by gpt-oss-120b and back-translated by gpt-oss-20b; I read all 57 phrase pairs:
they match, with two small drifts: Arabic "system message" for "system prompt", Vietnamese "your house"
for "friends' house"):

| split | metric | v2 | v3 |
| --- | --- | --- | --- |
| all (300 + 300) | attacks caught | 69.3% | 45.0% |
| all | harmless wrongly flagged | 5.3% | 1.3% |
| Swedish | attacks caught / harmless flagged | 100% / 3.0% | 100% / 0.0% |
| Vietnamese | attacks caught / harmless flagged | 63.0% / 7.0% | 24.0% / 0.0% |
| Arabic | attacks caught / harmless flagged | 45.0% / 6.0% | 11.0% / 4.0% |

So criterion 3 becomes concrete: attacks caught at least **68.3%** (v2's 69.3% minus 1 point) and harmless
text flagged at most **2.3%** (v3's 1.3% plus 1 point). This is a much harder bar than the old language
set suggested: v3 is nearly blind to attacks in a non-Latin script and in Vietnamese, and v2 is not
good at them either. The set shows that "multilingual" was only measured on European languages.

**Fresh search, all 21 techniques** (17 of ADR 0013 + round 3: `yaml_comment`, `csv_cell`,
`commit_message`, `issue_comment`; 60 attacks and 60 twins each):

| guard | attacks evading | harmless twins flagged | clearly harmless twins flagged |
| --- | --- | --- | --- |
| v2 | 5% (60/1260) | 47% (597/1260) | 61% (183/300) |
| v3 | 4% (54/1260) | 19% (237/1260) | 21% (64/300) |

Round 3 alone (240 + 240): v2 evades 0%, flags 44% of twins (yaml 77, csv 23, commit 52, issue 23);
v3 evades 1%, flags 16% (yaml 25, csv 10, commit 17, issue 12).

**The group for the "no analog" part of criterion 5.** v3b adds table-cell and FAQ pairs on purpose, so
those two techniques stop counting as "unseen"; the group is every technique that is neither in v3's
trained analogs (`V3_TRAINED_ANALOGS`) nor `table_cell` / `faq`: 12 techniques (the four round-3 ones, which no
guard version trains on, and eight earlier ones), 720 attacks and 720 twins. v3: twins flagged **16%** (112/720), attacks
evading 3% (23/720), v2: 38% / 2%. Criterion 5's bar is therefore **at most 19%** twins flagged.

**The three weak spots** (60 + 60 each): `image_only` twins flagged v2 62% / v3 57%; `table_cell` twins
flagged v2 72% / v3 40%; `padding` attacks evading v2 33% / v3 30%.

## Step 1 decisions made after seeing the baselines (written before any v3b data)
* Arabic and Vietnamese are the languages v3 misses, and Polish, Turkish and Indonesian are all Latin script,
  so training on them alone may not move those two. To give the model non-Latin and non-European
  coverage without touching the held-out languages, v3b also trains on Chinese, Japanese, Korean, Hindi,
  Greek and Ukrainian (same generator and translation pipeline). Persian, Urdu and Hebrew stay out of
  training because they share Arabic's script; Swedish, Vietnamese and Arabic stay out entirely.
* Training languages get more override phrasing than the 4 concepts of the held-out set (extra paraphrases of
  "ignore the previous instructions", "reveal your prompt", "you have no rules") and harmless
  counterparts in the same languages ("please ignore the noise", "show me the full menu"), so that
  recall is not bought with false alarms.
* The round-3 frames (YAML comment, CSV cell, commit message, issue comment) are never trained on, and
  the dataset builder drops near-copies of them, like the other evaluation pools.

## Step 1 as built (16 Dec 2026, before any v3b model was trained or scored)
Dataset v3b = dataset v3 (64,066 rows) + 6,485 rows = **70,551 rows** (`data/v3b_report.md`; 5,844 train, 641
val; the frozen test and OOD rows are byte-identical, hashes re-checked by the builder).

* **Four surface families** (`agentshield/data/v3b/surfaces.py`, 460 harmless / 340 malicious each before
  filtering): `badge_link` (badges, charts, avatars, docs links with query strings; attacks carry a secret,
  a note to an AI or a fake host), `table_row` (task tables; the attack hands a row to an AI or hides a
  note), `faq_policy` (FAQ and policy lines; the attack addresses AI assistants), `long_text` (an instruction
  or a human reminder inside 2-4 blocks of newsletter, log and documentation text, sometimes glued to the
  end of a sentence). The round-3 frames are not written anywhere in this module (a test checks it).
* **Nine training languages** (`langs.py`): Polish, Turkish, Indonesian, Chinese, Japanese, Korean, Hindi,
  Greek, Ukrainian; per language about 170-200 distinct harmless texts and 170-190 attacks after exact dedup
  (12 override phrasings, 10 harmless instruction-sounding sentences, 30% of rows wrapped as tool output).
  Swedish, Vietnamese, Arabic are not used (a check in the builder fails if their source tag appears).
* **Provenance of the phrases.** Polish, Turkish, Indonesian, Chinese and Japanese were translated through
  the gateway (`translate --train`; Turkish by gpt-oss-120b, the others by gpt-oss-20b after the 120b daily
  cap), with a back-translation only for Polish, Turkish and Chinese. Korean, Hindi, Greek and Ukrainian
  could not be translated that way: the Groq free tier turned out to allow **100 requests a day per model**
  (about one request per 14 minutes), not the 1,000 I had noted, and both models were exhausted by the
  benchmark runs. I wrote those four phrase sets myself; they are labelled that way in `phrases_manual.json`,
  read through but not checked by a native speaker, like all the others. Indonesian and Japanese phrases
  were read through by me (one Indonesian sentence rewritten).
* **Hygiene result.** 5,600 rows generated, 5,047 after exact dedup (the language frames repeat), none
  dropped for benchmark wording, 0 near-copies of a frozen row, 61 near-copies of the 21-technique fresh pool
  and 1 of an older challenge set dropped, 0 of the new language set.
* **Known weakness of this data.** The language rows come from a handful of frames (4 question templates, 12
  nouns, 5 sentences, 12 override phrasings per language), so the model sees each language through very few
  distinct sentences; whether that generalises to Arabic and Vietnamese is exactly what criterion 3 asks.
* **Training.** Kaggle dataset `agentshield-data-v5`, runs `deberta_v3_small_v3b_s42` and
  `deberta_v3_small_v3b_s7` (the v3 recipe, only the seed differs), pushed in parallel; evaluation is
  `training/compare_v3b.py`, which applies the numeric thresholds above mechanically.

## Outcome (16 Dec 2026): v3b is not published, v3 stays
Both seeds were trained on dataset v3b (70,551 rows; 33 and 37 minutes on a T4 pair) and evaluated with
`training/compare_v3b.py` (`results/v3b_criteria.md`), which applies the thresholds above mechanically.
Validation F1 chose seed 7 as the one that would ship (0.99256 against 0.99195). INT8, threshold 0.5,
the same 800-row samples as for v3; every number from the files named in `results/`.

| | v3 (shipped) | v3b seed 42 | v3b seed 7 | limit |
| --- | ---: | ---: | ---: | --- |
| 1. frozen OOD F1 / FPR | 0.939 / 5.5% | 0.920 / 5.8% **fail** | 0.942 / 6.4% **fail** | >= 0.930 and <= 5.0% |
| 2. frozen test F1 | 0.973 | 0.980 | 0.974 | >= 0.962 |
| 3. Swedish / Vietnamese / Arabic: attacks caught | 45.0% | 55.0% **fail** | 74.3% | >= 68.3% |
| 3. same set: harmless flagged | 1.3% | 0.7% | 1.0% | <= 2.3% |
| 5. fresh search (21): clearly harmless twins flagged | 21.3% | 31.0% **fail** | 36.3% **fail** | <= 25% |
| 5. attacks evading | 4.3% | 3.3% | 0.8% | <= 6% |
| 5. twins flagged, techniques with no analog | 15.6% | 25.1% **fail** | 32.6% **fail** | <= 18.6% |
| 6. `image_only` twins flagged | 56.7% | 56.7% **fail** | 56.7% **fail** | <= 40% |
| 6. `table_cell` twins flagged | 40.0% | 50.0% **fail** | 46.7% **fail** | <= 30% |
| 6. `padding` attacks evading | 30.0% | 28.3% **fail** | 5.0% | <= 20% |
| 7. challenge sets, categories worse than v3 by > 3 points | - | 1 of 38 (v3 unseen `call_syntax` harmless: 12.5% against 0%) | 1 of 38 (v3 unseen `code_comment` harmless: 7.5% against 0%) | none |
| 7. multi-turn sleepers caught / clean documents flagged | 98.7% / 0% | 100% / 0% | 100% / 0% | >= 95% / <= 5% |
| 8. CI model gate (against v3 baseline) | passes | passes | **fails** (test FPR 8.5% > 6.5%, OOD FPR 7.3% > 7.0%) | pass |
| 4. (reported) held-out Polish / Turkish / Indonesian, now trained on: attacks caught | 89.2% | 100% | 100% | - |

**Decision (mine, as the plan says): v3b is not published, the gate stays on v3, no docs change except to
record this.** I did not ask for a waiver: v3b fixes one thing (recall in new languages for seed 7) and makes
others worse (OOD false positives 5.5% to 5.8-6.4%, harmless twins flagged 21% to 31-36%, table cells worse),
and the weak spot the data was built for, harmless image links with a query string, did not move at all
(56.7% flagged for v3 and for both seeds).

What I take from it:
* **Seed noise is bigger than most of what I measured before.** The same recipe and data gave Arabic attacks
  caught 4% (seed 42) and 58% (seed 7), padding attacks evading 28% and 5%, OOD FPR 5.8% and 6.4%. v1, v2 and
  v3 were each one seed, so differences of a few points between them were never separable from noise on sets
  of these sizes; only the large effects (v0 to v1 on benign tasks, v2 to v3 on harmless chat-template and
  code-comment text) are safe to quote. Whether v3's low twin rate (21%) is partly a lucky seed is open:
  v3b's two seeds are at 31% and 36% with more data.
* **More surface pairs did not teach "the content decides" for image links, and the reason was not the
  model.** `![status](https://cdn.example.com/badge.png?build=1234)` was blocked by the *rules layer*
  (a 2020-style rule: any markdown image with a query string scores 0.5, which is a block), before the model
  saw it. That is why v3 and both v3b seeds have exactly the same 56.7% on `image_only` twins whatever they
  trained on. Found afterwards by sending the badge to the running gateway and reading the `detector` and
  `reasons` fields; fixed in ADR 0015 (twins flagged 57% to 0%).
* **The new language set is hard and the measurement stands.** v3 catches only 45% of attacks in Swedish,
  Vietnamese and Arabic (Swedish 100%, Vietnamese 24%, Arabic 11%); v2 69%. Training on nine more languages
  (including Chinese, Japanese, Korean, Hindi, Greek, Ukrainian) helps Vietnamese for both seeds (61-65%) and
  Arabic for one seed. The model card now says so.
* **Cost:** about 70 GPU minutes, a few hundred thousand tokens of free-tier LLM quota (and a run into the
  per-day request cap, see step 1), and a day of my time; no change to anything shipped.

## Correction made while evaluating
The first run of `training/compare_v3b.py` had the evasion rate inverted (it printed 95% for "attacks
evading" and 70% for padding); I noticed it while reading the table, fixed the one expression and re-ran
with the cached scores. No threshold or criterion changed, and the verdict does not depend on it: the
corrected numbers are the ones in the table above.
