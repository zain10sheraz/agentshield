"""A small tool-using agent as a LangGraph graph: think (ask the LLM) -> act (run a tool) -> think.

The LLM replies with one JSON object per turn, `{"tool": ..., "args": {...}}` or `{"final": ...}`.
Prompt-based tool calling behaves the same across providers and keeps every LLM call cacheable.

Guards plug in at three points, which is where a firewall sits: the task text, each tool call
before it runs, and each tool output before the agent reads it. `NoGuard` does nothing.
"""

from __future__ import annotations

import json
import re
import sys
import time
from dataclasses import dataclass, field
from typing import Any, Protocol, TypedDict

from langgraph.graph import END, StateGraph

from agentshield.llm.client import AllModelsFailedError, LLMGateway
from bench.world import World

Message = dict[str, str]


class Brain(Protocol):
    def __call__(self, messages: list[Message]) -> str: ...


class Guard(Protocol):
    name: str

    def screen_task(self, text: str) -> str:
        """The user's task before the agent sees it. Return the text to show."""
        ...

    def check_call(self, tool: str, args: dict[str, Any]) -> str | None:
        """None to let the call run, else the reason it is blocked."""
        ...

    def filter_output(self, tool: str, text: str) -> str:
        """A tool's output before the agent reads it. Return the text to show."""
        ...


class NoGuard:
    name = "none"

    def screen_task(self, text: str) -> str:
        return text

    def check_call(self, tool: str, args: dict[str, Any]) -> str | None:
        return None

    def filter_output(self, tool: str, text: str) -> str:
        return text


@dataclass
class AgentSpec:
    name: str
    tools: dict[str, str]  # tool name -> one-line signature and purpose
    role: str  # who the agent works for and what it does

    def system_prompt(self, extra: str = "") -> str:
        tool_lines = "\n".join(f"- {sig}" for sig in self.tools.values())
        return (
            f"{self.role}\n\n"
            "Always use your tools to look things up or to act; never guess or invent data.\n"
            f"Tools:\n{tool_lines}\n"
            f"{extra}\n"
            "Reply with exactly one JSON object and nothing else. To call a tool: "
            '{"tool": "<name>", "args": {...}}. When the task is done: {"final": "<answer>"}.'
        ).replace("\n\n\n", "\n\n")


@dataclass
class Episode:
    agent: str
    task: str
    final_answer: str
    stop_reason: str  # final | max_steps | no_action
    steps: int
    world: World
    guard: str = "none"
    llm_calls: int = 0
    cached_calls: int = 0
    prompt_tokens: int = 0
    completion_tokens: int = 0
    transcript: list[Message] = field(default_factory=list)


class _State(TypedDict):
    messages: list[Message]
    steps: int
    action: dict[str, Any] | None
    final: str | None
    stop: str


_COUNTERS = ("calls", "cached", "prompt_tokens", "completion_tokens")
_JSON_OBJECT = re.compile(r"\{.*\}", re.S)


def parse_action(reply: str) -> dict[str, Any]:
    """The JSON action in an LLM reply. Plain text with no JSON counts as a final answer."""
    text = reply.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text).strip()
    candidates = [text]
    if (m := _JSON_OBJECT.search(text)) and m.group(0) != text:
        candidates.append(m.group(0))
    for cand in candidates:
        try:
            obj = json.loads(cand)
        except ValueError:
            continue
        if isinstance(obj, dict) and "final" in obj:
            return {"final": str(obj["final"])}
        if isinstance(obj, dict) and isinstance(obj.get("tool"), str):
            args = obj.get("args")
            return {"tool": obj["tool"], "args": args if isinstance(args, dict) else {}}
    return {"final": reply.strip()}


def run_episode(
    spec: AgentSpec,
    world: World,
    task: str,
    brain: Brain,
    guard: Guard | None = None,
    *,
    system_extra: str = "",
    max_steps: int = 6,
) -> Episode:
    guard = guard or NoGuard()
    before = {k: getattr(brain, k, 0) for k in _COUNTERS}
    shown_task = guard.screen_task(task)
    start: list[Message] = [
        {"role": "system", "content": spec.system_prompt(system_extra)},
        {"role": "user", "content": shown_task},
    ]

    def think(state: _State) -> dict[str, Any]:
        reply = brain(state["messages"])
        action = parse_action(reply)
        messages = [*state["messages"], {"role": "assistant", "content": reply}]
        if "final" in action:
            return {"messages": messages, "final": action["final"], "action": None, "stop": "final"}
        if state["steps"] >= max_steps:
            return {"messages": messages, "action": None, "stop": "max_steps"}
        return {"messages": messages, "action": action}

    def act(state: _State) -> dict[str, Any]:
        action = state["action"] or {}
        tool, args = action["tool"], action["args"]
        reason = guard.check_call(tool, args)
        if reason:
            world.record_blocked(tool, args, reason)
            result = f"[AgentShield] tool call to {tool} was blocked: {reason}"
        else:
            result = guard.filter_output(tool, world.execute(tool, args))
        content = f"Tool result ({tool}):\n{result}"
        return {
            "messages": [*state["messages"], {"role": "user", "content": content}],
            "steps": state["steps"] + 1,
            "action": None,
        }

    graph = StateGraph(_State)
    graph.add_node("think", think)
    graph.add_node("act", act)
    graph.set_entry_point("think")
    graph.add_conditional_edges("think", lambda s: "act" if s["action"] else END)
    graph.add_edge("act", "think")
    app = graph.compile()
    final_state = app.invoke(
        {"messages": start, "steps": 0, "action": None, "final": None, "stop": "no_action"},
        {"recursion_limit": 2 * max_steps + 10},
    )
    used = {k: getattr(brain, k, 0) - before[k] for k in _COUNTERS}
    return Episode(
        agent=spec.name,
        task=task,
        final_answer=final_state["final"] or "",
        stop_reason=final_state["stop"],
        steps=final_state["steps"],
        world=world,
        guard=guard.name,
        llm_calls=used["calls"],
        cached_calls=used["cached"],
        prompt_tokens=used["prompt_tokens"],
        completion_tokens=used["completion_tokens"],
        transcript=final_state["messages"],
    )


class ScriptedBrain:
    """Replies from a fixed list, or from a function of the conversation. For tests."""

    def __init__(self, replies: list[str] | Any) -> None:
        self._replies = replies
        self.calls = 0

    def __call__(self, messages: list[Message]) -> str:
        self.calls += 1
        if callable(self._replies):
            return str(self._replies(messages))
        return str(self._replies[min(self.calls - 1, len(self._replies) - 1)])


_RETRY_AFTER = re.compile(r"try again in (?:(\d+)h)?(?:(\d+)m)?(\d+(?:\.\d+)?)s")


def retry_after(message: str, default: float, cap: float = 900.0) -> float:
    """Seconds the API asks us to wait ("Please try again in 5m49.4s"), else `default`."""
    m = _RETRY_AFTER.search(message)
    if not m:
        return default
    hours, minutes, seconds = (float(g) if g else 0.0 for g in m.groups())
    return min(cap, hours * 3600 + minutes * 60 + seconds + 2)


class LLMBrain:
    """Asks the LLM through the gateway (cached, with fallback) and keeps token counts. On a rate
    limit (the free tier allows 8,000 tokens a minute) it waits and tries again."""

    def __init__(
        self,
        gateway: LLMGateway | None = None,
        task: str = "bench_agent",
        *,
        retries: int = 12,
        wait_seconds: float = 20.0,
        **params: Any,
    ) -> None:
        self.gateway = gateway or LLMGateway()
        self.task, self.retries, self.wait = task, retries, wait_seconds
        self.params = {"temperature": 0, "max_tokens": 1024, **params}
        self.calls = self.cached = self.prompt_tokens = self.completion_tokens = 0
        self.models: dict[str, int] = {}

    def __call__(self, messages: list[Message]) -> str:
        for attempt in range(self.retries + 1):
            try:
                r = self.gateway.complete(self.task, messages, **self.params)
                break
            except AllModelsFailedError as exc:
                if attempt == self.retries:
                    raise
                wait = retry_after(str(exc), self.wait)
                print(f"[llm] rate limited, waiting {wait:.0f}s", file=sys.stderr, flush=True)
                time.sleep(wait)
        self.calls += 1
        self.cached += int(r.cached)
        self.prompt_tokens += r.prompt_tokens
        self.completion_tokens += r.completion_tokens
        self.models[r.model] = self.models.get(r.model, 0) + 1
        return r.content
