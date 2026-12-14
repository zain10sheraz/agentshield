# Day 14: shipping it

## What we built
* A **web UI** served by the gateway: an overview page with the real numbers, an about page (architecture,
  model, method, limits), a sign-in page, and the dashboard behind the login.
* **`make model`**: one command that downloads the exact published guard (pinned commit) so anyone can run it.
* A **README** whose first screen is a recording of the real demo agent, then the benchmark table with its
  caveats. A **demo script**, a **LinkedIn draft** and the **resume line** with measured numbers.

## Why this design
People judge a project in about thirty seconds. The README and overview page therefore lead with the one
result that matters (attack success 44% to 0%, harmless tasks still finishing) and put the weaknesses right
next to it. Honesty is a feature here: an interviewer who finds a limit you already stated trusts the rest.

Concepts: a **session cookie** is a signed note the server hands your browser after you sign in; because it is
signed (HMAC) with a key only the server knows, the browser cannot forge or edit it. A **content-security
policy** is a header telling the browser which sources a page may load from; ours says "only this server".

## Trade-off
Hand-written HTML and one shared login are simple and dependency-free, but not a product: no per-user
accounts, no CSRF tokens beyond SameSite cookies, and the checks API is open on the network. We chose a
design we can fully explain and test over one that looks bigger than it is, and wrote the gaps in ADR 0010.

## Interview questions
1. **How does your sign-in work, and what are its limits?** One account from environment variables,
   constant-time comparison, a throttle, and an HMAC-signed HTTP-only cookie with an expiry, all standard
   library. It protects a read-only log view; it is not multi-user, and the machine-to-machine API is
   deliberately open, so the gateway must sit on a trusted network or behind a proxy.
2. **Your headline is "44% to 0%". How would you challenge that number?** It is 0 of 48 attacks, one agent
   model, one seed, so the 95% interval runs to 7%; the attacks come from my own generators; and 0% was reached
   at first by also blocking 67% of harmless tasks, which is why I report harmless-task completion next to it
   and why v1 exists. The next steps are more seeds, a second agent model and a fresh adaptive round.
