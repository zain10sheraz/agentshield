# ADR 0004: Layered detection, windowed scanning and fail-loud configuration in the gateway

**Status:** accepted · 2026-12-12

## Context
The guard model reads at most 512 tokens (the first 128 and last 382 of a longer text). A web page or document can be far longer, and an attacker controls where in it the injection sits. The model is also about two orders of magnitude slower per call than the rules detector (rules about 0.1 ms, model 12-60 ms for short texts). The gateway sits on the hot path of every tool call.

## Decision
1. **Layered:** the rules detector runs first; a hit flags the text and skips the model. Otherwise the model decides.
2. **Windowed:** texts over 1,500 characters are cut into overlapping windows (300 characters of overlap) scored as one batch; the text's score is its worst window and the flagged windows give the spans for redaction. At most 16 windows are scanned (the first 8 and last 8 if there are more).
3. **Partial scans are visible:** a text that needs more than 16 windows gets `partial_scan: true` in the decision log and a reason. `scan.block_partial: true` in `configs/policy.yaml` blocks such texts instead of letting them through (default false).
4. **Fail loudly:** if `AGENTSHIELD_MODEL_DIR` is set and the model cannot load, startup fails; the gateway never silently falls back to the weaker rules-only detector. Unknown keys in `policy.yaml` are rejected, so a typo cannot turn a conditional rule into an unconditional one.
5. **Canary leaks block any tool**, not only HTTP calls, and the log stores `[canary]` instead of the value.

## Reasons
- Rules have high precision (0.93 on test, 0.998 on OOD), so letting them short-circuit saves the model call on obvious attacks.
- Windows close the middle-of-a-long-page hole that head+tail truncation leaves. Measured through the live gateway: three paraphrased injections (no rule keywords) placed alone, in the middle and at the end of 3-6.5k character pages were all blocked, and a clean 9.6k character page passed.
- Failing open on a very long page silently would let an attacker pad a page past the cap; making it visible and optionally blocking it is the honest minimum.

## Consequences
- **Cost grows with length:** about 12-32 ms for short texts, 0.6-1.3 s for a 3-6.5k character page and about 2.3 s for 9.6k characters on this laptop (2 threads), roughly 0.2 s per window. The first call after startup is slower (warm-up).
- **Beyond 16 windows (about 19,000 characters) the middle of a page is not scanned** unless `block_partial` is on. A page padded to that length can hide an injection in the unscanned middle; this is a known gap, not a solved problem.
- Window boundaries can cut an injection in two; the 300-character overlap covers sentences up to that length, longer instructions rely on the model recognising a fragment.
- The model's false-positive rate on unfamiliar benign text (OOD 17-20%) applies per window, so long benign pages have more chances to be flagged; the one clean 9.6k page we tried passed, which is one sample, not a rate.
