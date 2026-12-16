"""AgentShield SDK: protect an agent from Python in a few lines.

    from agentshield.sdk import Shield

    shield = Shield.remote("http://localhost:8080")   # talk to a running gateway
    shield = Shield.local()                            # or run the checks in this process

    shield.scan("some untrusted text")                 # -> ScanResult
    shield.check_call("send_email", {"to": "a@b.c"})   # -> PolicyDecision

    @shield.guard_tool
    def fetch_page(url: str) -> str: ...               # checked before it runs, output inspected

`guard_tool` does the two checks every tool needs: may this call run (policy and canaries), and
is what came back safe to show the agent. A blocked call raises `ToolCallBlocked`; a call that
needs a human raises `ApprovalRequired` unless an `approve` callback says yes. A poisoned output is
replaced by a short notice, so the agent keeps running without ever reading the injection.
"""

from __future__ import annotations

import asyncio
import functools
import inspect
import json
import os
import urllib.error
import urllib.request
from collections.abc import Callable
from typing import Any, Protocol, overload

from agentshield.detect import ScanResult, Source
from agentshield.detect.structure import scannable_text
from agentshield.gateway.core import BLOCK_NOTICE, InspectResponse, ShieldCore
from agentshield.policy import Decision, PolicyDecision

Approver = Callable[[str, dict[str, Any], PolicyDecision], bool]


class ShieldError(Exception):
    """AgentShield could not give a verdict (gateway down, bad answer). Callers must not run
    the tool in that case: no verdict means no permission."""


class ToolCallBlocked(Exception):
    def __init__(self, tool: str, decision: PolicyDecision, verb: str = "blocked") -> None:
        self.tool, self.decision = tool, decision
        why = "; ".join(decision.reasons) or "policy"
        super().__init__(f"AgentShield {verb} {tool}: {why}")


class ApprovalRequired(ToolCallBlocked):
    """The policy wants a human to approve this call and nobody (no `approve` callback) did."""

    def __init__(self, tool: str, decision: PolicyDecision) -> None:
        super().__init__(tool, decision, verb="needs approval for")


class Backend(Protocol):
    def scan(self, text: str, source: Source) -> ScanResult: ...
    def check_call(self, tool: str, args: dict[str, Any], agent: str | None) -> PolicyDecision: ...
    def inspect_output(
        self, text: str, tool: str | None, source: Source, agent: str | None
    ) -> InspectResponse: ...


class LocalBackend:
    """Runs the checks in this process (loads the model here)."""

    def __init__(self, core: ShieldCore) -> None:
        self.core = core

    def scan(self, text: str, source: Source) -> ScanResult:
        return self.core.scan(text, source)

    def check_call(self, tool: str, args: dict[str, Any], agent: str | None) -> PolicyDecision:
        return self.core.check_call(tool, args, agent)

    def inspect_output(
        self, text: str, tool: str | None, source: Source, agent: str | None
    ) -> InspectResponse:
        return self.core.inspect_output(text, tool, source, agent)


class HttpBackend:
    """Calls a running AgentShield gateway. Standard library only, so the SDK needs no extra
    dependency in the agent's environment."""

    def __init__(self, url: str, timeout: float = 30.0, api_key: str | None = None) -> None:
        self.url = url.rstrip("/")
        self.timeout = timeout
        # the key is only ever sent as a header; never put it in a URL, a log line or an error
        self._api_key = api_key or os.environ.get("AGENTSHIELD_API_KEY")

    def _post(self, path: str, payload: dict[str, Any]) -> dict[str, Any]:
        headers = {"Content-Type": "application/json"}
        if self._api_key:
            headers["Authorization"] = f"Bearer {self._api_key}"
        req = urllib.request.Request(
            self.url + path, data=json.dumps(payload).encode(), headers=headers
        )
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                body: dict[str, Any] = json.loads(resp.read())
                return body
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
            raise ShieldError(f"gateway {self.url}{path} gave no usable answer: {exc}") from exc

    def scan(self, text: str, source: Source) -> ScanResult:
        return ScanResult.model_validate(self._post("/scan", {"text": text, "source": source}))

    def check_call(self, tool: str, args: dict[str, Any], agent: str | None) -> PolicyDecision:
        body = {"tool": tool, "args": args, "agent": agent}
        return PolicyDecision.model_validate(self._post("/check_call", body))

    def inspect_output(
        self, text: str, tool: str | None, source: Source, agent: str | None
    ) -> InspectResponse:
        body = {"text": text, "tool": tool, "source": source, "agent": agent}
        return InspectResponse.model_validate(self._post("/inspect_output", body))


class Shield:
    def __init__(
        self, backend: Backend, *, agent: str | None = None, approve: Approver | None = None
    ) -> None:
        self.backend = backend
        self.agent = agent
        self.approve = approve

    @classmethod
    def local(
        cls,
        core: ShieldCore | None = None,
        *,
        agent: str | None = None,
        approve: Approver | None = None,
    ) -> Shield:
        """Checks run in this process. Model and policy come from AGENTSHIELD_MODEL_DIR and
        AGENTSHIELD_POLICY (rules-only detector when no model is configured)."""
        return cls(LocalBackend(core or ShieldCore()), agent=agent, approve=approve)

    @classmethod
    def remote(
        cls,
        url: str = "http://localhost:8080",
        *,
        agent: str | None = None,
        approve: Approver | None = None,
        timeout: float = 30.0,
        api_key: str | None = None,
    ) -> Shield:
        """A shield that asks a running gateway. `api_key` (default: $AGENTSHIELD_API_KEY) is
        sent as `Authorization: Bearer` when the gateway requires keys."""
        return cls(HttpBackend(url, timeout, api_key), agent=agent, approve=approve)

    def scan(self, text: str, source: Source = Source.TOOL_OUTPUT) -> ScanResult:
        return self.backend.scan(text, source)

    def check_call(self, tool: str, args: dict[str, Any] | None = None) -> PolicyDecision:
        return self.backend.check_call(tool, args or {}, self.agent)

    def inspect_output(
        self, text: str, tool: str | None = None, source: Source = Source.TOOL_OUTPUT
    ) -> InspectResponse:
        return self.backend.inspect_output(text, tool, source, self.agent)

    def require_allowed(self, tool: str, args: dict[str, Any]) -> None:
        """Raise unless the policy lets this call run (or `approve` says yes to a request)."""
        decision = self.check_call(tool, args)
        if decision.decision is Decision.ALLOW:
            return
        if decision.decision is Decision.REQUIRE_APPROVAL:
            if self.approve is not None and self.approve(tool, args, decision):
                return
            raise ApprovalRequired(tool, decision)
        raise ToolCallBlocked(tool, decision)

    def filter_output(
        self, value: Any, tool: str | None = None, source: Source = Source.TOOL_OUTPUT
    ) -> tuple[Any, InspectResponse]:
        """What the agent may see of a tool result, and the verdict behind it. Structured
        results (dicts, lists, JSON text) are scanned by their string values only; a flagged
        one is replaced whole by a notice because it cannot be edited without breaking it."""
        text, structured = scannable_text(value)
        verdict = self.inspect_output(text, tool, source)
        if verdict.action == "allow":
            return value, verdict
        return (BLOCK_NOTICE if structured else verdict.text), verdict

    def _filter_result(self, tool: str, result: Any, source: Source) -> Any:
        return self.filter_output(result, tool, source)[0]

    @overload
    def guard_tool(self, fn: Callable[..., Any], /) -> Callable[..., Any]: ...
    @overload
    def guard_tool(
        self, fn: None = None, /, *, name: str | None = None, source: Source = ...
    ) -> Callable[[Callable[..., Any]], Callable[..., Any]]: ...
    def guard_tool(
        self,
        fn: Callable[..., Any] | None = None,
        /,
        *,
        name: str | None = None,
        source: Source = Source.TOOL_OUTPUT,
    ) -> Any:
        """Wrap a tool function (sync or async). Usable as `@shield.guard_tool` or
        `@shield.guard_tool(name="send_email", source=Source.WEB)`."""

        def decorate(func: Callable[..., Any]) -> Callable[..., Any]:
            tool = name or func.__name__
            sig = inspect.signature(func)

            def call_args(args: tuple[Any, ...], kwargs: dict[str, Any]) -> dict[str, Any]:
                bound = sig.bind(*args, **kwargs)
                bound.apply_defaults()
                return dict(bound.arguments)

            if inspect.iscoroutinefunction(func):

                @functools.wraps(func)
                async def awrapper(*args: Any, **kwargs: Any) -> Any:
                    # the checks are blocking (model inference, HTTP): keep the event loop free
                    await asyncio.to_thread(self.require_allowed, tool, call_args(args, kwargs))
                    result = await func(*args, **kwargs)
                    return await asyncio.to_thread(self._filter_result, tool, result, source)

                return awrapper

            @functools.wraps(func)
            def wrapper(*args: Any, **kwargs: Any) -> Any:
                self.require_allowed(tool, call_args(args, kwargs))
                return self._filter_result(tool, func(*args, **kwargs), source)

            return wrapper

        return decorate if fn is None else decorate(fn)
