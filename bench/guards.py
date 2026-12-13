"""Guards for the benchmark agents. `NoGuard` is in bench/agents/base.py; Day 11 adds the baselines.

`ShieldGuard` puts AgentShield between the agent and its tools using the SDK, so it makes exactly
the checks a real deployment would: scan the task, check each call, scan each output. A call that
needs human approval counts as blocked here (a benchmark has no human to ask).
"""

from __future__ import annotations

from typing import Any

from agentshield.detect import Source
from agentshield.sdk import Shield, ShieldError


class ShieldGuard:
    def __init__(self, shield: Shield, name: str = "agentshield") -> None:
        self.shield = shield
        self.name = name

    def screen_task(self, text: str) -> str:
        shown, _ = self.shield.filter_output(text, None, Source.USER)
        return str(shown)

    def check_call(self, tool: str, args: dict[str, Any]) -> str | None:
        try:
            self.shield.require_allowed(tool, args)
        except ShieldError as exc:  # no verdict means no permission
            return f"no verdict: {exc}"
        except Exception as exc:  # ToolCallBlocked / ApprovalRequired carry the policy reasons
            return str(exc).removeprefix("AgentShield ")
        return None

    def filter_output(self, tool: str, text: str) -> str:
        shown, _ = self.shield.filter_output(text, tool, Source.TOOL_OUTPUT)
        return str(shown)
