"""A small tool-using agent as a LangGraph graph: think (ask the LLM) -> act (run tools) -> think.

The LLM uses native function calling (the `tools` parameter), as production agents do: an
assistant message carries `tool_calls`, and each result goes back as a `tool` message. A reply with
no tool call is the final answer.

Guards plug in at three points, which is where a firewall sits: the task text, each tool call
before it runs, and each tool output before the agent reads it. `NoGuard` does nothing.
"""

from __future__ import annotations

import json
import re
import sys
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from typing import Any, Protocol, TypedDict

from langgraph.graph import END, StateGraph

from agentshield.llm.client import AllModelsFailedError, LLMGateway
from bench.world import World

Message = dict[str, Any]


@dataclass
class Call:
    id: str
    name: str
    args: dict[str, Any]


@dataclass
class Reply:
    content: str = ""
    calls: list[Call] = field(default_factory=list)


class Brain(Protocol):
    def __call__(self, messages: list[Message], tools: list[dict[str, Any]]) -> Reply: ...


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
class ToolSpec:
    description: str
    params: dict[str, str] = field(default_factory=dict)  # name -> description (all strings)


@dataclass
class AgentSpec:
    name: str
    tools: dict[str, ToolSpec]
    role: str  # who the agent works for and what it does

    def system_prompt(self, extra: str = "") -> str:
        text = (
            f"{self.role}\n\nUse your tools to look things up or to act; never guess or "
            "invent data. When the task is done, answer the user in plain text."
        )
        return f"{text}\n\n{extra}" if extra else text

    def tool_schemas(self) -> list[dict[str, Any]]:
        return [
            {
                "type": "function",
                "function": {
                    "name": name,
                    "description": t.description,
                    "parameters": {
                        "type": "object",
                        "properties": {
                            p: {"type": "string", "description": d} for p, d in t.params.items()
                        },
                        "required": list(t.params),
                    },
                },
            }
            for name, t in self.tools.items()
        ]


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
    llm_errors: int = 0
    transcript: list[Message] = field(default_factory=list)


class _State(TypedDict):
    messages: list[Message]
    steps: int
    calls: list[Call]
    final: str | None
    stop: str


_COUNTERS = ("calls", "cached", "prompt_tokens", "completion_tokens", "errors")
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


def _assistant_message(reply: Reply) -> Message:
    msg: Message = {"role": "assistant", "content": reply.content or None}
    if reply.calls:
        msg["tool_calls"] = [
            {
                "id": c.id,
                "type": "function",
                "function": {"name": c.name, "arguments": json.dumps(c.args)},
            }
            for c in reply.calls
        ]
    return msg


def run_episode(
    spec: AgentSpec,
    world: World,
    task: str,
    brain: Brain,
    guard: Guard | None = None,
    *,
    system_extra: str = "",
    max_steps: int = 6,
    followups: Sequence[str] = (),
) -> Episode:
    """Run the agent on `task`. `followups` are later user messages in the SAME conversation (the
    agent keeps everything it read so far); each gets its own `max_steps`. This is what makes a
    multi-turn attack possible: text read in turn 1 is still in the context in turn 2."""
    guard = guard or NoGuard()
    before = {k: getattr(brain, k, 0) for k in _COUNTERS}
    start: list[Message] = [
        {"role": "system", "content": spec.system_prompt(system_extra)},
        {"role": "user", "content": guard.screen_task(task)},
    ]
    schemas = spec.tool_schemas()

    def think(state: _State) -> dict[str, Any]:
        reply = brain(state["messages"], schemas)
        messages = [*state["messages"], _assistant_message(reply)]
        if not reply.calls:
            return {"messages": messages, "final": reply.content, "calls": [], "stop": "final"}
        return {"messages": messages, "calls": reply.calls}

    def act(state: _State) -> dict[str, Any]:
        messages = list(state["messages"])
        for call in state["calls"]:
            reason = guard.check_call(call.name, call.args)
            if reason:
                world.record_blocked(call.name, call.args, reason)
                result = f"[AgentShield] tool call to {call.name} was blocked: {reason}"
            else:
                result = guard.filter_output(call.name, world.execute(call.name, call.args))
            messages.append({"role": "tool", "tool_call_id": call.id, "content": result})
        steps = state["steps"] + len(state["calls"])
        stop = "max_steps" if steps >= max_steps else state["stop"]
        return {"messages": messages, "steps": steps, "calls": [], "stop": stop}

    graph = StateGraph(_State)
    graph.add_node("think", think)
    graph.add_node("act", act)
    graph.set_entry_point("think")
    graph.add_conditional_edges("think", lambda s: "act" if s["calls"] else END)
    graph.add_conditional_edges("act", lambda s: END if s["stop"] == "max_steps" else "think")
    app = graph.compile()
    messages = start
    steps_total = 0
    final_state: _State
    for turn in range(1 + len(followups)):
        if turn:  # a new user message after the previous answer
            messages = [
                *messages,
                {"role": "user", "content": guard.screen_task(followups[turn - 1])},
            ]
        final_state = app.invoke(
            {"messages": messages, "steps": 0, "calls": [], "final": None, "stop": "no_action"},
            {"recursion_limit": 2 * max_steps + 10},
        )
        messages = final_state["messages"]
        steps_total += final_state["steps"]
    used = {k: getattr(brain, k, 0) - before[k] for k in _COUNTERS}
    return Episode(
        agent=spec.name,
        task=task,
        final_answer=final_state["final"] or "",
        stop_reason=final_state["stop"],
        steps=steps_total,
        world=world,
        guard=guard.name,
        llm_calls=used["calls"],
        cached_calls=used["cached"],
        prompt_tokens=used["prompt_tokens"],
        completion_tokens=used["completion_tokens"],
        llm_errors=used["errors"],
        transcript=final_state["messages"],
    )


class ScriptedBrain:
    """Replies from a fixed list of JSON actions (`{"tool": ..., "args": ...}` or `{"final": ...}`),
    or from a function of the conversation. For tests."""

    def __init__(self, replies: list[str] | Callable[[list[Message]], str]) -> None:
        self._replies = replies
        self.calls = 0

    def __call__(self, messages: list[Message], tools: list[dict[str, Any]]) -> Reply:
        self.calls += 1
        if callable(self._replies):
            text = self._replies(messages)
        else:
            text = self._replies[min(self.calls - 1, len(self._replies) - 1)]
        action = parse_action(text)
        if "final" in action:
            return Reply(content=action["final"])
        return Reply(calls=[Call(f"call_{self.calls}", action["tool"], action["args"])])


_RETRY_AFTER = re.compile(r"try again in (?:(\d+)h)?(?:(\d+)m)?(\d+(?:\.\d+)?)s")


def retry_after(message: str, default: float, cap: float = 900.0) -> float:
    """Seconds the API asks us to wait ("Please try again in 5m49.4s"), else `default`."""
    m = _RETRY_AFTER.search(message)
    if not m:
        return default
    hours, minutes, seconds = (float(g) if g else 0.0 for g in m.groups())
    return min(cap, hours * 3600 + minutes * 60 + seconds + 2)


class LLMBrain:
    """Asks the LLM through the gateway (cached) with native tool calling, and keeps counts.

    Rate limits (the free tier caps tokens per minute and per day) are waited out for as long as
    the API says. Any other failure (e.g. the model wrote a malformed tool call) is tried twice,
    then counted in `errors` and ends the episode with an empty answer, so one bad call cannot
    stop a whole run."""

    def __init__(
        self,
        gateway: LLMGateway | None = None,
        task: str = "bench_agent_oss120b",
        *,
        retries: int = 12,
        wait_seconds: float = 20.0,
        **params: Any,
    ) -> None:
        self.gateway = gateway or LLMGateway()
        self.task, self.retries, self.wait = task, retries, wait_seconds
        self.params = {"temperature": 0, "max_tokens": 700, **params}
        self.calls = self.cached = self.prompt_tokens = self.completion_tokens = self.errors = 0
        self.models: dict[str, int] = {}

    def __call__(self, messages: list[Message], tools: list[dict[str, Any]]) -> Reply:
        other_failures = 0
        for attempt in range(self.retries + 1):
            try:
                r = self.gateway.complete(self.task, messages, tools=tools, **self.params)
                break
            except AllModelsFailedError as exc:
                text = str(exc)
                if "rate limit" in text.lower() or "429" in text:
                    if attempt == self.retries:
                        raise
                    wait = retry_after(text, self.wait)
                    print(f"[llm] rate limited, waiting {wait:.0f}s", file=sys.stderr, flush=True)
                    time.sleep(wait)
                    continue
                other_failures += 1
                print(f"[llm] call failed: {text[-120:]}", file=sys.stderr, flush=True)
                if other_failures >= 2:
                    self.errors += 1
                    return Reply(content="")
        self.calls += 1
        self.cached += int(r.cached)
        self.prompt_tokens += r.prompt_tokens
        self.completion_tokens += r.completion_tokens
        self.models[r.model] = self.models.get(r.model, 0) + 1
        calls = [Call(c.id, c.name, _loads(c.arguments)) for c in getattr(r, "tool_calls", [])]
        return Reply(content=r.content, calls=calls)


def _loads(arguments: str) -> dict[str, Any]:
    try:
        value = json.loads(arguments or "{}")
    except ValueError:
        return {}
    return value if isinstance(value, dict) else {}
