# ADR 0010: A web UI served by the gateway, with a sign-in

**Status:** accepted · 2026-12-14

## Context
The Day 12 dashboard was one unauthenticated page. A project that is meant to be shown (to recruiters, to a
team trying it out) needs a front door: what it is, proof that it works, a way in, and a dashboard that is
not open to anyone who can reach the port.

## Decisions
1. **Serve the site from the gateway, as plain HTML files.** `agentshield/gateway/web/` holds `landing`,
   `about`, `login`, `dashboard` and one `site.css`; `pages.py` fills two placeholders (navigation, footer).
   No framework, no build step, no JavaScript framework, no template engine. The Docker image stays under
   500 MB and the site works offline. Cost: more hand-written HTML than a component framework would need, and
   no client-side routing; for four pages that is the simpler design.
2. **Nothing is loaded from third parties.** No web fonts, scripts, images or analytics; a content-security
   policy (`default-src 'self'`) and `X-Frame-Options: DENY` are set on every page, and a test checks that
   no page references an external asset. Cost: system fonts instead of a brand typeface.
3. **One account, signed cookies, standard library only.** `DASHBOARD_USER` / `DASHBOARD_PASSWORD`; a random
   password printed once in the log when none is set (so a fresh container is never open). A session is
   `user|expiry|HMAC-SHA256`, HTTP-only and `SameSite=Lax`, 12 hours. Credentials are compared in constant
   time, and five failures a minute from one address lock that address out for the minute. No user database,
   no OAuth: this protects a read-only log view, not a multi-tenant product. Cost: one shared login, no
   per-user audit trail.
4. **The agent-facing API stays open.** `/scan`, `/check_call`, `/inspect_output` and `/health` need no
   session, because agents and the MCP proxy call them machine to machine. `/dashboard`, `/stats` and
   `/decisions` (the log) need a session. Anyone who can reach the port can still use the checks, so the
   gateway belongs on a trusted network or behind a reverse proxy; the docs say so. An API key for the checks
   endpoints is the obvious next step.
5. **The page quotes the benchmark, and a test keeps them honest.** The headline numbers on the overview come
   from `bench/results/latest.md`; a test reads that report and fails if the page no longer shows the same
   unprotected attack success, harmless tasks done and tasks interrupted.
6. **Show the failure modes on the page.** The overview has an "honest limits" block next to the results, not
   below the fold on another page.

## Consequences
* The model (`make model`) and the site are one command each; the first screen a reviewer sees explains and
  proves the project.
* If the web UI grows (per-user accounts, approving held tool calls from the browser), it should move to a
  proper session store and CSRF tokens on state-changing forms; today only login and logout are forms.
