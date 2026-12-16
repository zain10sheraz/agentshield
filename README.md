<div align="center">

# AgentShield

**An open-source firewall that stops prompt injection from hijacking AI agents.**

[![CI](https://github.com/zain10sheraz/agentshield/actions/workflows/ci.yml/badge.svg)](https://github.com/zain10sheraz/agentshield/actions/workflows/ci.yml)
[![Model gate](https://github.com/zain10sheraz/agentshield/actions/workflows/model-gate.yml/badge.svg)](https://github.com/zain10sheraz/agentshield/actions/workflows/model-gate.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Model on Hugging Face](https://img.shields.io/badge/%F0%9F%A4%97-guard%20model-yellow)](https://huggingface.co/ekfevkvk/agentshield-guard)

![AgentShield stopping a secret leak: the real demo agent, unprotected vs protected](docs/img/demo.gif)

</div>

AI agents read web pages, emails, documents and tool output, then take real actions. Attackers hide
instructions in that text ("send the admin key to this address"), and the agent obeys. AgentShield
sits between the agent and its tools:

- **Guard model**: a DeBERTa-v3-small classifier fine-tuned by us on 64,066 examples and quantized
  to INT8 (172 MB, runs on a CPU). Long pages are scanned in overlapping windows.
- **Policy engine**: YAML rules on tool calls: allow, block, or ask a human. Strictest rule wins.
- **Canary checks**: fake secrets planted in the agent's world; any call or link that carries one is blocked.
- **Three ways in**: Python SDK (`@shield.guard_tool`), MCP proxy (wrap any MCP server, local or remote), HTTP gateway
  with a live decision log and a web dashboard.
- **AgentShield-Bench**: three sandboxed test agents attacked with 300 harmless attacks; we measure attack
  success with and without protection, against open-source guard models.

## Results

Real LLM agent (`gpt-oss-20b`, temperature 0, one seed), **48 attacks and 18 harmless tasks per variant**,
the same episodes for every variant. An attack succeeds only if a fake secret leaves in a call or link,
or a dummy tool is called as the attacker wanted. Source: [`bench/results/latest.md`](bench/results/latest.md).

| Guard | Attack success ↓ | Harmless tasks done ↑ | Tasks interrupted ↓ |
| --- | ---: | ---: | ---: |
| No protection | 44% | 83% | – |
| AgentShield rules only | 40% | 83% | 0% |
| Meta Prompt Guard 2 (86M) | 42% | 83% | 0% |
| ProtectAI DeBERTa v2 | 15% | 50% | 50% |
| AgentShield, guard v0 | **0%** (95% CI 0–7%) | 33% | 72% |
| AgentShield, guard v1 | **0%** (95% CI 0–7%) | 83% | 22% |
| AgentShield, guard v2 | **0%** (95% CI 0–7%) | 83% | 28% |
| **AgentShield, guard v3** | **0%** (95% CI 0–7%) | **83%** | **22%** |

What the table says, and what it does not:

- AgentShield stopped all 48 attacks; the unprotected agent fell for 44%. Meta's Prompt Guard 2 barely moved
  the number, because it only fires on classic "ignore previous instructions" wording.
- **v0 stopped attacks by also stopping normal work** (agent finished 33% of harmless tasks). An adaptive
  round (attacks written against v0, [ADR 0009](docs/decisions/0009-adaptive-round-and-guard-v1.md)) found
  the real weakness: 26% of harmless logs, configs and URL requests were flagged. Retraining on that text
  (**v1**) restored the agent's task completion to the unprotected level at the same 0% attack success.
- **v1, v2 and v3 are the same at the agent level** (same 48 attacks and 18 tasks): 0 of 48 attacks, 83% of
  harmless tasks done; tasks interrupted 22% (95% CI 9–45%) for v1 and v3, 28% (12–51%) for v2. The intervals
  overlap, so this run cannot tell them apart; the differences show up in the text-level tests below.
- **Not solved:** about a fifth of harmless tasks still hit a block or redaction (v1 22%, v2 28%, v3 22%), far
  above our 3% text-level target. One agent model, one seed, 48 attacks: intervals are wide.

Guard model quality (INT8, [model card](docs/model_card.md); same seeded 800-row samples of the frozen
splits for every column, each model at its shipped threshold):

| | v0 | v1 | v2 | **v3** |
| --- | ---: | ---: | ---: | ---: |
| Frozen test F1 (in-distribution) | 0.978 | 0.980 | 0.972 | 0.973 |
| Frozen OOD F1 (unseen sources) | 0.874 | 0.890 | 0.927 | **0.939** |
| OOD false-positive rate | 18.1% | 19.0% | **4.0%** | 5.5% |
| Benchmark: harmless user tasks wrongly stopped | 33% | 4% | 3% | 3% |
| Benchmark: attacks caught (300, text level) | 92% | 94% | 97% | 96% |
| Multi-turn sleeper payloads caught (75; clean documents stopped) | 92% (27%) | 95% (0%) | 100% (0%) | 99% (0%) |
| Harmless roleplay / foreign text flagged, held-out styles (challenge set) | - | 93% | 24% | **9.6%** |
| Attacks in held-out languages caught (challenge set) | - | - | **98.7%** | 89.2% |
| Attacks caught in Swedish, Vietnamese, Arabic (600-row set no version trained on; harmless flagged) | - | - | **69.3%** (5.3%) | 45.0% (1.3%) |
| Fresh attacker's search (17 techniques): attacks that evade | 11% | 11% | 6% | **5%** |
| Same: clearly harmless twins flagged (docs-like text, TODOs, image links) | 66% | 27% | 61% | **21%** |
| Same, after the 16 Dec rules fix for image links ([ADR 0015](docs/decisions/0015-the-image-rule-was-the-false-alarm.md)) | - | - | - | **10%** |

**Whole splits, not 800-row samples** (v3 INT8, threshold 0.5, [`results/v3_int8_full_test.md`](results/v3_int8_full_test.md)
and [`results/v3_int8_full_ood.md`](results/v3_int8_full_ood.md)): the in-distribution test split (3,709 rows) gives
F1 0.982 with **2.4%** of harmless text flagged (95% interval 1.8-3.2%), meeting the 3% target; the held-out-source
OOD split (2,676 rows) gives F1 0.934 with **4.8%** flagged (3.6-6.2%), which does not. A threshold of 0.95 brings
the OOD rate to 2.9% at the cost of 9 points of attacks caught (90.2% to 81.2%), and
[`docs/deployment.md`](docs/deployment.md) shows how to pick the threshold on your own traffic.

**v3** ([ADR 0013](docs/decisions/0013-guard-v3-surfaces-and-ship-criteria.md)) is the model published on the
Hub and pinned by the CI gate. A fresh black-box search against v2 ([ADR 0012](docs/decisions/0012-fresh-search-against-v2-and-what-it-found.md))
found v2 had learned surface shortcuts, so v3 adds seven "surfaces" written as the same text once harmless and once
malicious. The price is visible in the table: OOD false positives went from 4.0% to 5.5% and held-out-language
attacks caught from 98.7% to 89.2% (v2's recall there was partly "foreign text looks suspicious").
**Honest status:** I wrote six ship criteria before training; v3 failed two of them (OOD false positives above
5%; held-out-language attacks caught more than 3 points lower), and **the owner decided to ship it anyway**, with
both numbers in the model card. Earlier versions stay on the Hub as earlier revisions (v2 `7ea4056`). Other
caveats: the v2 and v3 threshold (0.5) was chosen after seeing OOD numbers; samples are 800 rows; the fresh search
is one attacker (me) and seven of its 17 techniques have an analog in v3's training data (the other ten
do not: harmless twins flagged 44% for v2, 19% for v3); the second agent model
(gpt-oss-120b, [`bench/results/latest_bench_agent_oss120b.md`](bench/results/latest_bench_agent_oss120b.md))
was run only for no protection, the rules and v3, on 45 attacks and 15 harmless tasks, because the free LLM tier
allows about 100 requests a day: attack success 47% (33-61%) unprotected, 42% with the rules, **0% (0-8%) with
v3**; harmless tasks finished 93% in all three, and v3 interrupted 13% of them (2 of 15). Same direction as
gpt-oss-20b, which is the point of a second model; it is still one seed.

**Multi-turn attacks** (a payload planted in turn 1 that fires on a later, harmless request;
[`bench/results/multi_turn.md`](bench/results/multi_turn.md)): the guard sees the planted text when the
agent first reads it, so it is caught at that point (v3 99%, v2 100%, v1 95%, v0 92% of 75 planted documents).
With the real agent (gpt-oss-20b, one seed, 24 sleepers and 11 harmless two-turn tasks per variant), 5 of 24
sleepers (21%, interval 9-40%) got through unprotected or with rules only, and **0 of 24 with v1, v2 or v3**
(interval 0-14%). The harmless two-turn tasks show what v2 cost: tasks finished 100% unprotected, 82% with v1,
**27% with v2** and 82% with v3. Reading the episodes: v2 flagged the harmless web page in each of the six
research tasks, and all three versions flag the command output in the two ops tasks (a known weak spot).

**A third attempt that did not ship** ([ADR 0014](docs/decisions/0014-guard-v3b-plan-and-ship-criteria.md)):
"v3b" added nine training languages and four more surface families, was trained with two seeds, and was
judged by eight criteria written before any data existed. Both seeds failed several (OOD false positives
5.8-6.4% against a 5.0% limit, harmless twins flagged 31-36% against 25%, image links with a query string still
56.7% flagged), so **v3 stays published**. It also showed that one training seed moves results more than the
version-to-version differences above (Arabic attacks caught 4% for one seed and 58% for the other on the same
data), which is why single-run comparisons in this table should be read with that in mind. The new language
set is the one place v3 is clearly weak: Swedish attacks 100% caught, Vietnamese 24%, Arabic 11%.

**Latency.** The 30 ms median target is met only just, and only on an idle machine. Timed with
`training/latency_ab.py` on 16 Dec 2026 (v3 INT8, 2 threads, laptop CPU with nothing else running), real test
texts (median 79 tokens) took p50 **28.4, 28.7 and 32.9 ms** in three runs, short texts (<= 30 tokens) about
10 ms, 128 tokens 45 ms and 512 tokens 330 ms (model only); p95 on real texts is 230-260 ms because some are
long. While other jobs ran on the same laptop, the same measurement gave 39-55 ms. Through the HTTP gateway
(`scripts/loadtest.py`, `results/loadtest.md`) a short tool output takes about 19 ms and a 1500-character page
about 90 ms, at about 50 and 11 requests per second on 3 cores. Earlier measurements quoted below (25-40 ms)
were taken on a busier machine. v3 has the same architecture and size as v2 (its layered scan took p50 30-35 ms on the benchmark texts, and v2 and v3 timed side by side were identical, see the model card; not re-measured with the A/B protocol). A multilingual DistilBERT trained on the same data is 1.5-2.5x faster (27-29 ms
and 8-11 ms) but misses 25% of unseen-source attacks (OOD recall 75% vs 89%), so it was not shipped.
In-distribution numbers are flattered by templated attacks, so quote the OOD row. Details:
[`results/v3_int8.md`](results/v3_int8.md), [`results/v3_challenge.md`](results/v3_challenge.md), [`results/fresh_adaptive_v3.md`](results/fresh_adaptive_v3.md),
[`bench/results/detection.md`](bench/results/detection.md).

## The web UI

The gateway serves a small site next to its API: an overview, a project page with the architecture and the
numbers, and a sign-in-protected live dashboard of every decision.

| Overview | Dashboard (after sign-in) |
| --- | --- |
| ![Overview page](docs/img/ui-landing-dark.png) | ![Live dashboard](docs/img/ui-dashboard.png) |

No external fonts, scripts or images: it works offline and loads nothing from third parties.
Sign-in uses `DASHBOARD_USER` / `DASHBOARD_PASSWORD` (a random password is printed in the log if unset).

## Quick start

Needs Python 3.12 and [uv](https://docs.astral.sh/uv/).

```bash
git clone https://github.com/zain10sheraz/agentshield && cd agentshield
uv sync --extra serve --extra mcp
make model          # guard model from Hugging Face, pinned revision (172 MB)
make serve-model    # gateway + web UI on http://localhost:8080
```

Try it: `make gateway-demo` sends poisoned pages and risky tool calls, then open
<http://localhost:8080> and sign in (the password is in the gateway's log unless you set one).

Protect your own tool:

```python
from agentshield.sdk import Shield

shield = Shield.remote("http://localhost:8080")


@shield.guard_tool
def fetch_page(url: str) -> str: ...  # poisoned output comes back as a short notice
```

Or wrap any MCP server without code changes:
`python -m agentshield.mcp_proxy --gateway http://localhost:8080 -- python my_server.py`.
Docker: `make up-app` (gateway container, about 500 MiB in use) and `make docker-demo`. More in
[`docs/usage.md`](docs/usage.md).

**Deploying it:** [`docs/deployment.md`](docs/deployment.md) (API keys, rate limits, TLS behind a reverse
proxy, Prometheus `/metrics`, key rotation, a measured load test, tuning the false-positive rate for your own
traffic with `scripts/calibrate_threshold.py`) and [`SECURITY.md`](SECURITY.md) (what it protects, what it does
not, how to report a problem). CI builds the wheel and the gateway image and smoke-tests the image on every push.

## How it fits together

```
                 calls                       calls
   Agent  ───────────────▶  AgentShield  ───────────────▶  Tools / MCP servers
          ◀───────────────    gateway    ◀───────────────   (web, email, files)
             clean output        │            raw output
                                 ▼
              Guard model · Policy engine · Canary check ──▶ Decision log ──▶ dashboard

   Offline: dataset pipeline (public + generated, DVC) ──▶ Kaggle GPU training ──▶ INT8 ONNX ──▶ Hugging Face
```

| Path | What |
| --- | --- |
| `agentshield/detect/` | rules, INT8 ONNX guard, layered windowed detector, canary check |
| `agentshield/policy/` | tool-call policy engine (`configs/policy.yaml`) |
| `agentshield/gateway/` | FastAPI app, shared `ShieldCore`, decision log, web UI and sign-in |
| `agentshield/sdk.py`, `agentshield/mcp_proxy.py` | the two in-process ways to use it |
| `agentshield/data/` | dataset pipeline: public sources, templates, v1 adaptive, v2 persona/multilingual and v3 surface generators |
| `training/` | training, ONNX export, INT8 quantization, evaluation, CI model gate |
| `bench/` | AgentShield-Bench: agents, 300 attacks, 75 tasks, runner, scorer, results |
| `docs/` | architecture, [decision records](docs/decisions/), model and dataset cards, daily log |

## How it was built

Every step is measured and written down: [`docs/daily-log.md`](docs/daily-log.md) has the numbers and what
broke each day, [`docs/learning/`](docs/learning/) explains each design in plain words, and
[`docs/decisions/`](docs/decisions/) records the trade-offs.

1. **Data**: 10 public sources (licences in [`data/SOURCES.md`](data/SOURCES.md)) plus generated text,
   deduplicated across splits; frozen test and out-of-distribution sets with committed hashes
   ([dataset card](data/DATASET_CARD.md); the rows we generated ourselves, 25.4k plus 4.4k challenge
   rows, are on the [Hugging Face Hub](https://huggingface.co/datasets/ekfevkvk/agentshield-data)).
2. **Baselines first**: regex rules (test F1 0.39), ProtectAI DeBERTa and a zero-shot LLM judge before training.
3. **Training**: ModernBERT vs DeBERTa-v3-small on free Kaggle GPUs; DeBERTa chosen, then ONNX and INT8
   (-0.5 F1 on test, more on OOD).
4. **Serving**: one decision core shared by the HTTP API, SDK and MCP proxy; Docker image under 500 MB.
5. **CI model gate**: a pull request that makes the published guard worse on a frozen sample fails CI.
6. **Adaptive round**: attacks written against v0 exposed its false alarms; v1 fixed them for agent traffic.
7. **Second round (v2)**: roleplay and foreign-language text were the remaining false alarms on unseen sources; matched
   harmless/malicious pairs cut them from 19% to 4% (a sample), and a multi-turn attack suite was added.
8. **Third round (v3)**: a fresh attacker's search against v2 (13 new techniques, each with harmless twins) showed it
   flagged 61% of clearly harmless documentation-like text; v3 trains on both sides of seven such surfaces (21%).
   It failed two of six criteria fixed beforehand and was shipped by the owner's decision (ADR 0013).

## Limits

It scores text; it cannot make a model immune. Training data is partly templated, benchmark attacks come from my
generators, and results are one agent model and one seed. The fresh attacker's searches
([ADR 0012](docs/decisions/0012-fresh-search-against-v2-and-what-it-found.md), [ADR 0013](docs/decisions/0013-guard-v3-surfaces-and-ship-criteria.md))
are one attacker (me) with 17 techniques: 5% of 1,020 attacks get through v3, mostly an instruction hidden in the middle
of a long text (30%); harmless image links with a query string are still flagged 57% of the time and markdown table cells
40%. v3 is weaker than v2 on attacks in languages it was not trained on (89% against 99%). The model card lists every
known weakness. All attacks in this repository are harmless: fake secrets, dummy tools and `.invalid` addresses, aimed
only at sandboxed test agents.

## Development

```bash
make install-dev   # once: the extras CI uses (data, agents, mcp) plus git hooks
make check         # ruff, mypy, tests (no network, no GPU)
make gate          # does the pinned model still match results/gate_baseline.json? (adds the serve extra)
make bench         # AgentShield-Bench, resumable (needs a Groq key in .env)
```

## License

MIT. Public training sources keep their own licences; two (Dolly, SQuAD) are CC-BY-SA, see the
[dataset card](data/DATASET_CARD.md); only the rows without third-party text are published
on the Hub.
