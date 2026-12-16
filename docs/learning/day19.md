# Day 19: making it deployable, and measuring the number the target is really about

## What we built
Everything a security tool needs before it faces a network: optional API keys on the gateway, a rate limit per
key, a request-size cap, Prometheus metrics, a `Secure` cookie behind TLS, a wheel that carries its own default
policy, a CI job that builds the image and smoke-tests it, a tag-triggered release workflow, a security policy, a
deployment guide, a load-test script and a script that picks the guard's threshold on *your* harmless traffic. The
MCP proxy stopped handing its credentials to the server it wraps, started reading embedded resources and resource
links (they used to pass through unread) and learned to wrap a remote server. Then I scored the INT8 guard on the
**whole** test and OOD splits instead of 800-row samples, and finished the two benchmark runs that the free LLM tier
had left partial.

## Why this design
* **Keys are optional and off by default.** A local demo should work with zero setup, and a deployment should be
  one environment variable away from authenticated. `/health` stays open and says which mode it is in, so a probe
  (and a human) can tell an open gateway from a protected one.
* **The limit is per key.** A global limit lets one noisy agent starve the others; a per-key bucket makes each
  client's budget its own. It lives in the process, so it is a single-worker design; the guide says so instead of
  pretending to be a distributed limiter.
* **The proxy is guarding against its own upstream.** The wrapped MCP server is the thing that might be hostile,
  so it must not inherit the proxy's key. A one-line environment filter closes a hole that no scanner would find.
* **Measure the whole split.** An 800-row sample of the OOD split has about 127 harmless rows; one more false alarm
  moves the rate by 0.8 points. On the whole split (1,028 harmless) the rate is 4.8% with an interval of 3.6-6.2%.
  The honest answer to "is FPR <= 3% met?" is: yes on the in-distribution test split (2.4%), no on unseen sources
  (4.8%), and reachable there only at a threshold of 0.95 that costs 9 points of recall.

## Trade-off
The threshold is the only dial that trades false alarms for misses, and no setting makes both small on text the
model has not seen. Rather than hide that behind a default, the project ships a tool that measures it on the
deployer's own text. That moves work to the user, but a false-positive rate is a property of *their* traffic, not
of our test set.

## Two likely interview questions
1. **Why not just raise the threshold until false positives are under 3%?** Because it is a trade, not a fix. On the
   whole OOD split, 0.95 gives 2.9% false alarms but catches 81% of attacks instead of 90%. Whether that is right
   depends on what a miss costs against what a false block costs (an agent that cannot read its inbox is also a
   failure). The better fix is more varied harmless training text; the threshold is the emergency dial.
2. **How do you know the rate limiter and the key check actually work, not just that the tests pass?** Two layers:
   unit tests with an injected clock (refill, per-key buckets, forgetting idle principals), and a real container
   started by `scripts/smoke_image.sh` that must answer 401 without a key and a verdict with one. The second layer
   runs in CI on every push, so a Dockerfile change that breaks startup fails before it reaches anyone.
