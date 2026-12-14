"""The gateway's web pages: a landing page, an about page, a sign-in page and the dashboard.

Plain HTML files in `web/` with two placeholders, `{{nav}}` and `{{footer}}`, filled here. No
template engine, no external fonts, scripts or images, so the pages work offline and load nothing
from third parties.
"""

from __future__ import annotations

from html import escape
from pathlib import Path

WEB = Path(__file__).with_name("web")
GITHUB = "https://github.com/zain10sheraz/agentshield"
MODEL = "https://huggingface.co/ekfevkvk/agentshield-guard"

LOGO = (
    '<svg viewBox="0 0 32 32" aria-hidden="true"><defs>'
    '<linearGradient id="lg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#7aa2ff"/>'
    '<stop offset="1" stop-color="#5eead4"/></linearGradient></defs>'
    '<path d="M16 2.5 4.5 7v8.2c0 7 4.7 12.3 11.5 14.3 6.8-2 11.5-7.3 11.5-14.3V7z" '
    'fill="url(#lg)"/>'
    '<path d="m10.5 16.2 4 4 7.2-8" stroke="#07101f" stroke-width="2.6" fill="none" '
    'stroke-linecap="round" stroke-linejoin="round"/></svg>'
)

NAV_LINKS = (("/", "Home", "home"), ("/#how", "How it works", ""), ("/#results", "Results", ""),
             ("/about", "About", "about"))  # fmt: skip

CSP = (
    "default-src 'self'; style-src 'self' 'unsafe-inline'; script-src 'self' 'unsafe-inline'; "
    "img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; "
    "form-action 'self'"
)


def nav(active: str, signed_in: bool) -> str:
    links = "".join(
        f'<a href="{href}"{" aria-current=page" if key and key == active else ""}>{label}</a>'
        for href, label, key in NAV_LINKS
    )
    if signed_in:
        current = " aria-current=page" if active == "dashboard" else ""
        links += f'<a href="/dashboard"{current}>Dashboard</a>'
        right = (
            f'<a class="btn small ghost" href="{GITHUB}">GitHub</a>'
            '<form method="post" action="/logout" style="margin:0">'
            '<button class="btn small" type="submit">Sign out</button></form>'
        )
    else:
        right = (
            f'<a class="btn small ghost" href="{GITHUB}">GitHub</a>'
            '<a class="btn small primary" href="/login">Sign in</a>'
        )
    return (
        '<nav class="nav" aria-label="Main"><div class="wrap">'
        f'<a class="brand" href="/">{LOGO}AgentShield</a>'
        f'<div class="nav-links">{links}</div><div class="nav-right">{right}</div></div></nav>'
    )


def footer() -> str:
    return (
        '<footer><div class="wrap"><div>AgentShield · open-source prompt-injection firewall · MIT'
        "<br>All attacks in the benchmark are harmless: fake secrets, dummy tools, "
        "sandboxed agents.</div>"
        f'<div class="cols"><a href="{GITHUB}">GitHub</a><a href="{MODEL}">Model</a>'
        f'<a href="{GITHUB}/blob/main/docs/model_card.md">Model card</a>'
        f'<a href="{GITHUB}/tree/main/docs/decisions">Decisions</a></div></div></footer>'
    )


def render(name: str, active: str = "", signed_in: bool = False) -> str:
    html = (WEB / f"{name}.html").read_text(encoding="utf-8")
    return html.replace("{{nav}}", nav(active, signed_in)).replace("{{footer}}", footer())


def login_page(error: str | None = None) -> str:
    html = (WEB / "login.html").read_text(encoding="utf-8")
    box = f'<div class="alert" role="alert">{escape(error)}</div>' if error else ""
    return html.replace("{{logo}}", LOGO).replace("{{error}}", box)


def stylesheet() -> str:
    return (WEB / "site.css").read_text(encoding="utf-8")
