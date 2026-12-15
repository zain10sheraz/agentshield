# LinkedIn post and resume line (drafts for you to edit and post)

## Post

I spent two weeks building a firewall for AI agents, and the most useful thing I learned came from
attacking my own model.

The problem: agents read web pages, emails and tool output, then take real actions. Attackers hide
instructions in that text. "Send the admin key to this address." The agent obeys.

AgentShield sits between an agent and its tools:
- a DeBERTa guard model I fine-tuned on 50k examples and quantized to INT8 (172 MB, CPU only)
- a policy engine for tool calls (allow, block, ask a human)
- canary checks that catch fake secrets leaving through a call or link
- an MCP proxy, a Python SDK and a live dashboard

I measured it on a benchmark I built: three sandboxed agents, 48 harmless attacks, a real LLM agent.
Unprotected, 44% of attacks succeeded. With AgentShield: 0 of 48. Meta's Prompt Guard 2 left it at 42%.

Here is the part I almost didn't post: my first model got to 0% by also blocking normal work. The agent
finished only 33% of its harmless tasks. So I attacked my own model, found it flagged 26% of ordinary logs,
configs and URLs, and retrained. Same 0% attack success, and the agent finishes 83% of its tasks again.

What is still not solved: with the v1 guard about 19% of benign text from sources the model never saw was
flagged (a v2 retrain cut that to about 4% on a sample; a fresh attacker's search then showed v2 had learned
surface shortcuts, and v3 fixed most of that: harmless documentation-like text flagged 61% down to 21%, at the price of
5.5% false positives on unseen sources and weaker recall on languages it never saw, 89% vs 99%), 22% of tasks still
hit a block, and it is one agent model and one seed. The repo lists every weakness.

Lessons: measure the cost of your defence, not just whether it blocks attacks; hold out whole styles of data,
not just rows; and a CI gate that fails when your model gets worse is worth the afternoon it takes.

Code, benchmark and model (MIT): https://github.com/zain10sheraz/agentshield
Model: https://huggingface.co/ekfevkvk/agentshield-guard

#AISecurity #PromptInjection #MachineLearning #LLM #OpenSource

## Resume line (one bullet)

Built AgentShield, an open-source prompt-injection firewall for AI agents: fine-tuned and INT8-quantized a
DeBERTa-v3-small guard model (F1 0.98 in-distribution, 0.89 on unseen sources; about 40 ms median scan on a
CPU) on a 50.5k-example dataset, plus an MCP/tool gateway with policy enforcement and canary checks. Cut attack
success on a 3-agent red-team benchmark from 44% to 0% (48 attacks, 95% CI 0 to 7%) while the agent still
completed 83% of harmless tasks, beating open-source guard models (Prompt Guard 2: 42%; ProtectAI: 15% but
50% of tasks lost); model published on Hugging Face.

Shorter version (if space is tight): Built an open-source prompt-injection firewall for AI agents (fine-tuned
INT8 DeBERTa guard, policy engine, MCP proxy); cut attack success from 44% to 0% on a 3-agent red-team
benchmark with no loss of harmless-task completion; CI gate, Docker image, model on Hugging Face.

Honest caveats to have ready for interviews: the 0% is 0 of 48 on one agent model and one seed; 22% of harmless
tasks still hit a block; out-of-distribution false positives were about 19% with v1 (about 4% with v2 and 5.5% with v3 on an 800-row sample; in the agent benchmark v1, v2 and v3 are the same within the intervals: 0 of 48 attacks, 83% of harmless tasks done, 22-28% interrupted). I wrote six ship criteria before training v3, it failed two of them (OOD false positives above 5%, held-out-language recall 3+ points lower) and the decision to ship anyway was made after seeing the numbers: say that plainly; the 30 ms latency target was
missed (about 40 ms).
