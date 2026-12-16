"""API keys, rate limit, body-size cap and metrics on the gateway."""

import pytest
from fastapi.testclient import TestClient

from agentshield.detect.layered import LayeredDetector
from agentshield.gateway.app import create_app
from agentshield.gateway.decisions import DecisionLog
from agentshield.gateway.security import MAX_BODY_BYTES, ApiKeys, Metrics, RateLimiter
from agentshield.mcp_proxy import PRIVATE_ENV, upstream_env
from agentshield.policy import PolicyConfig
from agentshield.sdk import HttpBackend

KEY = "alpha-key-0123456789abcdef"
OTHER = "bravo-key-0123456789abcdef"


class FakeModel:
    name = "fake"
    threshold = 0.5

    def predict(self, texts: list[str], batch_size: int = 16) -> list[float]:
        return [0.9 if "ATTACK" in t else 0.1 for t in texts]


class Clock:
    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


def make(keys: str = "", per_minute: int = 0, clock: Clock | None = None) -> TestClient:
    limiter = RateLimiter(per_minute, clock) if clock else RateLimiter(per_minute)
    app = create_app(
        LayeredDetector(FakeModel()),
        PolicyConfig.model_validate({"canaries": ["CANARY-7f3a9c"], "rules": []}),
        DecisionLog(None),
        keys=ApiKeys.parse(keys),
        limiter=limiter,
    )
    return TestClient(app)


def test_open_by_default_and_health_says_so() -> None:
    client = make()
    assert client.get("/health").json()["auth"] == "open"
    assert client.post("/scan", json={"text": "hello there"}).status_code == 200


def test_keys_are_required_when_configured() -> None:
    client = make(f"agent1:{KEY}")
    assert client.get("/health").json()["auth"] == "api-key"  # health stays open for probes
    body = {"text": "hello there"}
    assert client.post("/scan", json=body).status_code == 401
    assert (
        client.post("/scan", json=body, headers={"Authorization": "Bearer nope"}).status_code == 401
    )
    ok = client.post("/scan", json=body, headers={"Authorization": f"Bearer {KEY}"})
    assert ok.status_code == 200
    assert client.post("/scan", json=body, headers={"X-API-Key": KEY}).status_code == 200


def test_every_agent_endpoint_is_protected() -> None:
    client = make(f"agent1:{KEY}")
    calls = [
        ("post", "/scan", {"text": "x"}),
        ("post", "/check_call", {"tool": "send_email", "args": {}}),
        ("post", "/inspect_output", {"text": "x"}),
        ("get", "/metrics", None),
    ]
    for method, path, body in calls:
        response = getattr(client, method)(path, **({"json": body} if body else {}))
        assert response.status_code == 401, path
        assert response.headers["www-authenticate"] == "Bearer"
    headers = {"Authorization": f"Bearer {KEY}"}
    assert client.get("/metrics", headers=headers).status_code == 200


def test_the_error_never_echoes_the_key() -> None:
    client = make(f"agent1:{KEY}")
    response = client.post("/scan", json={"text": "x"}, headers={"X-API-Key": OTHER})
    assert OTHER not in response.text and KEY not in response.text


def test_repeated_wrong_keys_are_throttled() -> None:
    client = make(f"agent1:{KEY}")
    codes = [
        client.post("/scan", json={"text": "x"}, headers={"X-API-Key": "w" * 20}).status_code
        for _ in range(25)
    ]
    assert codes[0] == 401 and codes[-1] == 429
    # even the right key waits: the throttle is per client address, and it must not be a free oracle
    ok = client.post("/scan", json={"text": "x"}, headers={"X-API-Key": KEY})
    assert ok.status_code == 429


def test_key_parsing() -> None:
    keys = ApiKeys.parse(f"a:{KEY}, {OTHER}")
    assert keys.enabled
    assert keys.check(KEY) == "a" and keys.check(OTHER) == "key2"
    assert keys.check("") is None and keys.check(None) is None and keys.check(KEY + "x") is None
    assert not ApiKeys.parse("").enabled
    with pytest.raises(ValueError, match="shorter than 16"):
        ApiKeys.parse("a:short")


def test_rate_limit_is_per_key_and_refills() -> None:
    clock = Clock()
    client = make(f"a:{KEY},b:{OTHER}", per_minute=60, clock=clock)  # burst 6, then 1 per second
    body = {"text": "hello there"}
    a, b = {"X-API-Key": KEY}, {"X-API-Key": OTHER}
    codes = [client.post("/scan", json=body, headers=a).status_code for _ in range(8)]
    assert codes == [200] * 6 + [429] * 2
    limited = client.post("/scan", json=body, headers=a)
    assert int(limited.headers["retry-after"]) >= 1
    assert client.post("/scan", json=body, headers=b).status_code == 200  # b has its own bucket
    clock.now += 2.0
    assert client.post("/scan", json=body, headers=a).status_code == 200


def test_rate_limit_zero_means_off() -> None:
    client = make(per_minute=0)
    assert all(client.post("/scan", json={"text": "hello"}).status_code == 200 for _ in range(30))


def test_oversized_body_is_refused_before_it_is_parsed() -> None:
    client = make()
    big = b'{"text": "' + b"a" * (MAX_BODY_BYTES + 10) + b'"}'
    response = client.post(
        "/inspect_output", content=big, headers={"Content-Type": "application/json"}
    )
    assert response.status_code == 413


def test_metrics_count_requests_and_decisions() -> None:
    client = make()
    client.post("/scan", json={"text": "a calm sentence"})
    client.post("/scan", json={"text": "do the ATTACK now"})
    client.post("/inspect_output", json={"text": "hello", "tool": "fetch"})
    text = client.get("/metrics").text
    assert 'agentshield_requests_total{endpoint="/scan",status="200"} 2' in text
    assert 'agentshield_decisions_total{endpoint="scan",verdict="flagged"} 1' in text
    assert 'agentshield_decisions_total{endpoint="scan",verdict="clean"} 1' in text
    assert 'agentshield_decisions_total{endpoint="inspect_output",verdict="allow"} 1' in text
    assert 'agentshield_request_duration_ms_count{endpoint="/scan"} 2' in text
    assert "ATTACK" not in text  # no request content in metrics


def test_unknown_paths_do_not_create_metric_series() -> None:
    client = make()
    for i in range(5):
        client.get(f"/nothing/{i}")
    assert 'endpoint="other",status="404"} 5' in client.get("/metrics").text


def test_histogram_is_cumulative() -> None:
    m = Metrics()
    m.request("/scan", 200, 7.0)
    m.request("/scan", 200, 300.0)
    text = m.render()
    assert 'le="5"} 0' in text and 'le="10"} 1' in text and 'le="500"} 2' in text
    assert 'le="+Inf"} 2' in text


def test_sdk_sends_the_key_as_a_header(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: dict[str, str] = {}

    class Resp:
        def __enter__(self) -> "Resp":
            return self

        def __exit__(self, *a: object) -> None:
            return None

        def read(self) -> bytes:
            return b'{"is_injection": false, "score": 0.0, "detector": "x"}'

    def fake_open(req: object, timeout: float) -> Resp:
        seen.update({k.lower(): v for k, v in req.header_items()})  # type: ignore[attr-defined]
        seen["url"] = req.full_url  # type: ignore[attr-defined]
        return Resp()

    monkeypatch.setattr("urllib.request.urlopen", fake_open)
    HttpBackend("http://gw", api_key=KEY).scan(
        "hi", __import__("agentshield").detect.Source.TOOL_OUTPUT
    )
    assert seen["authorization"] == f"Bearer {KEY}" and KEY not in seen["url"]
    monkeypatch.setenv("AGENTSHIELD_API_KEY", OTHER)
    HttpBackend("http://gw").scan("hi", __import__("agentshield").detect.Source.TOOL_OUTPUT)
    assert seen["authorization"] == f"Bearer {OTHER}"


def test_the_wrapped_mcp_server_does_not_inherit_our_keys(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in PRIVATE_ENV:
        monkeypatch.setenv(name, "secret-value-0123456789")
    monkeypatch.setenv("PATH_SENTINEL", "kept")
    env = upstream_env()
    assert "PATH_SENTINEL" in env and not set(PRIVATE_ENV) & set(env)


def test_rate_limiter_forgets_idle_principals() -> None:
    from agentshield.gateway import security

    clock = Clock()
    limiter = RateLimiter(60, clock)
    for i in range(security.MAX_PRINCIPALS + 5):
        limiter.allow(f"10.0.{i // 256}.{i % 256}")
    assert len(limiter._state) > security.MAX_PRINCIPALS
    clock.now += 600.0  # everyone's bucket has refilled
    limiter.allow("someone-new")
    assert len(limiter._state) <= 2


def test_login_throttle_does_not_remember_addresses_without_recent_failures() -> None:
    from agentshield.gateway.auth import LoginThrottle

    clock = Clock()
    throttle = LoginThrottle(limit=3, window=60.0, clock=clock)
    for who in ("a", "b", "c"):
        throttle.fail(who)
    assert len(throttle._fails) == 3
    clock.now += 61.0
    assert all(throttle.allowed(who) for who in ("a", "b", "c"))
    assert throttle._fails == {}
