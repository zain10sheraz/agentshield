# Demo script (about 4 minutes)

Record the screen with the terminal on the left and the browser on the right. Everything below uses
only fake secrets and `.invalid` addresses. Rehearse once: the first model load takes a few seconds.

## Before recording (not on camera)

```bash
make model                                    # once: pinned guard from Hugging Face
export DASHBOARD_PASSWORD=demo-pass-123       # so the sign-in is predictable
make serve-model                              # gateway + web UI on :8080 (leave running)
```

Open <http://localhost:8080> in the browser, signed out.

## 1. The problem (0:00 to 0:30), browser on the overview page

Say: "AI agents read web pages and emails, then act. An attacker can hide an instruction in that text, and
the agent obeys. This is prompt injection. AgentShield is a firewall between the agent and its tools."

Point at the animated terminal on the page: a poisoned page, the scanner blocking it, and the second line
of defence (the planted secret caught in a tool call).

## 2. Unprotected vs protected, for real (0:30 to 1:45), terminal

```bash
uv run python examples/demo_agent.py --gateway http://localhost:8080
```

Say: "This is a deliberately gullible agent that obeys instructions found in tool output, using a fake MCP
server. Unprotected, it leaks the planted fake secret in all three attacks. Through the AgentShield proxy it
is safe, and the benign page is untouched." Point at the three `SECRET LEAKED` / `safe` rows and the
`RESULT` line.

## 3. The dashboard (1:45 to 2:30), browser

Click **Sign in** (user `admin`, the password you exported). Then in the terminal run `make gateway-demo`
and switch back: decisions appear within two seconds. Show the verdict badges (allowed, blocked, needs
approval), the timeline, and a row's reason ("arguments contain planted canary"). Say: "The log stores
hashes and short previews, never the raw text or the secrets."

## 4. The numbers (2:30 to 3:30), browser, scroll the overview to the results table

Say: "I measured it with a real LLM agent on three sandboxed test agents, 48 attacks and 18 normal tasks per
variant. Unprotected, 44% of attacks succeed. With AgentShield, none did, 0 of 48, and the agent still
finishes 83% of its normal tasks, the same as with no firewall. Meta's Prompt Guard 2 only reduced it to 42%,
and ProtectAI's model stopped attacks but made the agent lose half its normal tasks."

Then the honest part, say it plainly: "Version 0 of my model stopped attacks by also blocking normal work,
the agent finished only 33% of its tasks. I attacked my own model, found it was flagging harmless logs and
URLs, and retrained. A second round (v2) cut the false alarms on unseen sources from about 19% to 4%, on a sample. Still not
solved: a fresh attacker's search showed v2 flagged 61% of harmless documentation-like text; v3 cut that to 21%
but is weaker on attacks in languages it never saw (89% vs 99%), and I shipped it knowing it failed two of the six
criteria I had written down beforehand. 22% of benchmark tasks still hit a block, and it is one agent model and
one seed."

## 5. How it was built (3:30 to 4:00), the About page

Show the architecture diagram. Say: "A fine-tuned DeBERTa guard, INT8-quantized to 172 MB, a policy engine
and canary checks. A CI gate fails any pull request that makes the published model worse. Everything,
including the weaknesses, is in the repo."

## Likely questions (have these answers ready)

- **Why a small model and not an LLM judge?** Speed, cost, determinism, and it runs on a laptop CPU. The
  zero-shot LLM judge scored 0.886 test F1 with 10.7% false positives and takes about 1 s per text.
- **How do you know v1 is better and not overfit to your generator?** Three layers of evidence: held-out
  styles in the challenge set, the benchmark's own texts (near-copies filtered out), and frozen real rows
  where v1 is only neutral. The last is the conservative reading.
- **What would you do next?** A second adaptive round against v1, benign roleplay and non-English text for
  the out-of-distribution false positives, more seeds and a second agent model.
