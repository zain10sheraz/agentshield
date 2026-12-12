# Day 8 — The gateway: policy, layered scanning and a safe decision log

## What we built
- A **policy engine**: YAML rules that decide, per tool call, allow / require approval / block. Strictest rule wins. Any planted fake secret (canary) in the arguments of any tool blocks the call.
- A **layered detector**: cheap regex rules first; if they do not fire, the guard model reads the text in overlapping windows. Spans that look like injections can be redacted instead of blocking the whole page.
- Two gateway endpoints: `/check_call` (before a tool runs) and `/inspect_output` (before untrusted text reaches the agent), plus a JSONL **decision log** that stores fingerprints and short previews, never raw pages or secrets.

## Why this design
- **Two checkpoints, because there are two attack paths.** Injected text enters through tool outputs; damage leaves through tool calls. Scanning only inputs misses a model that was fooled anyway; checking only calls misses data the agent was tricked into reading. The canary check is the backstop for both.
- **Rules before the model.** Regex costs about 0.1 ms and catches the blunt attacks; the model (12-60 ms for short text, seconds for long pages) only runs when rules pass. Cheap first is a standard cascade.
- **Windows.** The model sees at most 512 tokens, but web pages are long. Overlapping windows keep an attack that straddles a boundary visible to at least one window.
- **Fail closed.** An unknown YAML key is an error, a missing recipient is treated as outside the allowed list, and a model that is configured but cannot load stops the server instead of silently falling back to rules only.
- **Log without leaking.** A security log that stores page text and secrets becomes the leak. We keep a hash, a 60-character preview of arguments and `[canary]` in place of any planted value.

## Trade-off
Windowing multiplies latency (a 9.6k-character page took about 2.3 s) and we cap it at 16 windows, so a page of about 19k characters or more is only partly scanned. A hidden attack in the unscanned middle would pass. Instead of hiding that, the detector reports `partial`, the log records it, and the policy option `block_partial` lets a deployment choose safety over availability. The default stays off because blocking every long benign page would make the firewall unusable.

## Interview questions
1. **Why not just run the model on the whole page?** The model has a 512-token context, so you must truncate or split. Truncating loses everything in the middle; windows cost more time but keep coverage. We bound cost with a cap and say plainly what the cap leaves unscanned.
2. **Why scan outputs and also check calls?** They stop different failures. Output scanning prevents the agent from ever reading the instruction; call checking limits damage if the model misses it (our detector's OOD false-negative rate is not zero). Defense in depth: assume each layer sometimes fails and make the next one independent, which is why the canary check does not depend on the model at all.
