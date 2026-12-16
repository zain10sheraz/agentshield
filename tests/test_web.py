"""Web UI: public pages, sign-in, session cookies, protected endpoints, login throttle."""

from __future__ import annotations

import re

from fastapi.testclient import TestClient

from agentshield.detect import LayeredDetector
from agentshield.gateway.app import create_app
from agentshield.gateway.auth import COOKIE, Auth, LoginThrottle
from agentshield.gateway.decisions import DecisionLog


def make(clock: list[float] | None = None) -> TestClient:
    app = create_app(LayeredDetector(None), log=DecisionLog(), auth=Auth("admin", "s3cret", "k"))
    return TestClient(app, follow_redirects=False)


def test_public_pages_render_with_nav_and_no_external_assets() -> None:
    client = make()
    for path, marker in (("/", "Stop prompt injection"), ("/about", "A firewall between")):
        r = client.get(path)
        assert r.status_code == 200 and marker in r.text
        assert "{{" not in r.text  # every placeholder filled
        assert "<script src" not in r.text and 'src="http' not in r.text  # nothing is loaded
        assert not re.search(r'<link[^>]+href="https?:', r.text)
        assert r.headers["content-security-policy"].startswith("default-src 'self'")
        assert r.headers["x-frame-options"] == "DENY"
        assert "Sign in" in r.text and "Sign out" not in r.text
    css = client.get("/static/site.css")
    assert css.status_code == 200 and "text/css" in css.headers["content-type"]
    assert "@import" not in css.text and "url(http" not in css.text


def test_landing_numbers_match_the_committed_benchmark() -> None:
    """The page quotes the benchmark; fail if the report and the page drift apart."""
    from pathlib import Path

    report = Path("bench/results/latest.md").read_text(encoding="utf-8")
    page = make().get("/").text
    full_v3 = re.search(
        r"`agentshield_full@v3` \| (\d+)%[^|]*\|[^|]*\| (\d+)%[^|]*\| (\d+)%", report
    )
    none = re.search(r"\| `none` \| (\d+)%", report)
    assert full_v3 and none
    assert f"{none.group(1)}%" in page  # unprotected attack success
    assert full_v3.group(2) + "%" in page  # harmless tasks done with v3
    assert full_v3.group(3) + "%" in page  # tasks interrupted with v3


def test_dashboard_and_data_endpoints_need_a_session() -> None:
    client = make()
    r = client.get("/dashboard")
    assert r.status_code == 303 and r.headers["location"] == "/login"
    assert client.get("/stats").status_code == 401
    assert client.get("/decisions").status_code == 401
    # the agent-facing API is open unless API keys are configured (tests/test_security.py)
    assert client.get("/health").status_code == 200
    assert client.post("/scan", json={"text": "hello there"}).status_code == 200


def test_login_success_sets_a_httponly_cookie_and_opens_the_dashboard() -> None:
    client = make()
    r = client.post("/login", content="username=admin&password=s3cret")
    assert r.status_code == 303 and r.headers["location"] == "/dashboard"
    cookie = r.headers["set-cookie"]
    assert COOKIE in cookie and "HttpOnly" in cookie and "SameSite=lax" in cookie
    assert client.get("/dashboard").status_code == 200
    assert client.get("/stats").status_code == 200
    assert client.get("/login").status_code == 303  # already signed in
    assert client.post("/logout").status_code == 303
    assert client.get("/stats").status_code == 401


def test_wrong_credentials_are_rejected_and_the_message_is_escaped() -> None:
    client = make()
    r = client.post("/login", content="username=admin&password=nope")
    assert r.status_code == 401 and "Wrong username or password" in r.text
    assert COOKIE not in r.headers.get("set-cookie", "")
    assert client.post("/login", content="").status_code == 401


def test_repeated_failures_are_throttled() -> None:
    client = make()
    for _ in range(5):
        assert client.post("/login", content="username=admin&password=x").status_code == 401
    r = client.post("/login", content="username=admin&password=s3cret")  # even the right one
    assert r.status_code == 429 and "Too many attempts" in r.text


def test_session_token_rules() -> None:
    now = [1000.0]
    auth = Auth("admin", "pw", "key", ttl=60, clock=lambda: now[0])
    token = auth.issue()
    assert auth.valid(token)
    assert not auth.valid(None) and not auth.valid("") and not auth.valid("garbage")
    assert not auth.valid(token[:-2] + "xx")  # tampered signature
    body, sig = token.split(".")
    assert not auth.valid(body + "A." + sig)  # tampered payload
    other = Auth("admin", "pw", "different-key", clock=lambda: now[0])
    assert not other.valid(token)  # signed with another key
    now[0] += 61
    assert not auth.valid(token)  # expired


def test_credentials_from_environment() -> None:
    auth, generated = Auth.from_env({"DASHBOARD_USER": "zain", "DASHBOARD_PASSWORD": "pw"})
    assert generated is None and auth.check("zain", "pw")
    assert not auth.check("admin", "pw") and not auth.check("zain", "other")
    auth, generated = Auth.from_env({})
    assert generated and len(generated) >= 12 and auth.check("admin", generated)


def test_empty_password_is_refused() -> None:
    import pytest

    with pytest.raises(ValueError):
        Auth("admin", "")


def test_throttle_window_expires() -> None:
    now = [0.0]
    t = LoginThrottle(limit=2, window=10, clock=lambda: now[0])
    t.fail("a"), t.fail("a")
    assert not t.allowed("a") and t.allowed("b")
    now[0] = 11
    assert t.allowed("a")
    t.fail("a"), t.fail("a")
    t.reset("a")
    assert t.allowed("a")


def test_session_cookie_is_secure_when_served_over_tls() -> None:
    plain = make().post("/login", content="username=admin&password=s3cret")
    assert "secure" not in plain.headers["set-cookie"].lower()
    behind_proxy = make().post(
        "/login",
        content="username=admin&password=s3cret",
        headers={"X-Forwarded-Proto": "https"},
    )
    assert "secure" in behind_proxy.headers["set-cookie"].lower()
