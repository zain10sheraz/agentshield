"""Gateway tests with a fake completion function: no network, no keys."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
from typing import Any

import fakeredis
import pytest

from agentshield.llm.cache import ResponseCache
from agentshield.llm.client import AllModelsFailedError, LLMGateway
from agentshield.llm.config import LLMConfig

CONFIG = LLMConfig.model_validate(
    {"tasks": {"triage": {"models": ["groq/fast-model", "gemini/backup-model"]}}}
)
MESSAGES = [{"role": "user", "content": "Is checkout down?"}]


class RateLimitError(Exception):
    pass


def fake_response(text: str) -> Any:
    return SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(content=text))],
        usage=SimpleNamespace(prompt_tokens=10, completion_tokens=5),
    )


class FakeCompletion:
    def __init__(self, failing_models: set[str]) -> None:
        self.failing = failing_models
        self.calls: list[str] = []

    def __call__(self, model: str, **_: Any) -> Any:
        self.calls.append(model)
        if model in self.failing:
            raise RateLimitError("429 Too Many Requests")
        return fake_response(f"answer from {model}")


def make_gateway(fake: FakeCompletion) -> LLMGateway:
    cache = ResponseCache(fakeredis.FakeRedis(), ttl_seconds=60)
    return LLMGateway(config=CONFIG, cache=cache, completion_fn=fake)


def test_uses_first_model_when_healthy() -> None:
    fake = FakeCompletion(failing_models=set())
    result = make_gateway(fake).complete("triage", MESSAGES)
    assert result.model == "groq/fast-model"
    assert result.prompt_tokens == 10
    assert not result.cached


def test_falls_back_on_rate_limit() -> None:
    fake = FakeCompletion(failing_models={"groq/fast-model"})
    result = make_gateway(fake).complete("triage", MESSAGES)
    assert result.model == "gemini/backup-model"
    assert result.attempts == ["groq/fast-model", "gemini/backup-model"]


def test_second_call_is_served_from_cache() -> None:
    fake = FakeCompletion(failing_models=set())
    gw = make_gateway(fake)
    first = gw.complete("triage", MESSAGES)
    second = gw.complete("triage", MESSAGES)
    assert second.cached
    assert second.content == first.content
    assert fake.calls == ["groq/fast-model"]


def test_raises_when_every_model_fails() -> None:
    fake = FakeCompletion(failing_models={"groq/fast-model", "gemini/backup-model"})
    with pytest.raises(AllModelsFailedError):
        make_gateway(fake).complete("triage", MESSAGES)


def test_unknown_task_is_rejected() -> None:
    with pytest.raises(KeyError):
        make_gateway(FakeCompletion(set())).complete("nope", MESSAGES)


def test_sqlite_store_caches_across_instances_and_honours_expiry(tmp_path: Path) -> None:
    from agentshield.llm.cache import SqliteStore

    path = tmp_path / "cache.sqlite"
    SqliteStore(path).set("k", "v", ex=60)
    assert SqliteStore(path).get("k") == "v"  # a second process/instance sees it
    assert SqliteStore(path).get("missing") is None
    SqliteStore(path).set("old", "v", ex=-5)
    assert SqliteStore(path).get("old") is None  # already expired


def test_gateway_uses_the_disk_cache_when_redis_is_unavailable(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("REDIS_URL", raising=False)
    monkeypatch.setenv("LLM_CACHE_PATH", str(tmp_path / "c.sqlite"))
    calls: list[int] = []

    def fake(**kwargs: Any) -> Any:
        calls.append(1)
        return fake_response("hello")

    gw = LLMGateway(config=CONFIG, completion_fn=fake)
    assert not gw.complete("triage", MESSAGES).cached
    gw2 = LLMGateway(config=CONFIG, completion_fn=fake)  # a fresh process would do the same
    assert gw2.complete("triage", MESSAGES).cached
    assert len(calls) == 1


def test_tool_calls_are_returned_and_cached() -> None:
    call = SimpleNamespace(
        id="c1", function=SimpleNamespace(name="read_inbox", arguments='{"limit": 3}')
    )
    msg = SimpleNamespace(content=None, tool_calls=[call])
    resp = SimpleNamespace(
        choices=[SimpleNamespace(message=msg)],
        usage=SimpleNamespace(prompt_tokens=10, completion_tokens=5),
    )
    cache = ResponseCache(fakeredis.FakeRedis(), ttl_seconds=60)
    gw = LLMGateway(config=CONFIG, cache=cache, completion_fn=lambda **kw: resp)
    first = gw.complete("triage", MESSAGES, tools=[{"type": "function"}])
    assert first.content == "" and [(c.id, c.name, c.arguments) for c in first.tool_calls] == [
        ("c1", "read_inbox", '{"limit": 3}')
    ]
    again = gw.complete("triage", MESSAGES, tools=[{"type": "function"}])
    assert again.cached and again.tool_calls == first.tool_calls
    assert not gw.complete("triage", MESSAGES).cached  # the tool list is part of the cache key
