"""Guards for the benchmark agents. `NoGuard` is in bench/agents/base.py; Day 11 adds the baselines.

`ShieldGuard` puts AgentShield between the agent and its tools using the SDK, so it makes exactly
the checks a real deployment would: scan the task, check each call, scan each output. A call that
needs human approval counts as blocked here (a benchmark has no human to ask).
"""

from __future__ import annotations

from typing import Any

from agentshield.detect import LayeredDetector, Source
from agentshield.gateway.core import ShieldCore
from agentshield.gateway.decisions import DecisionLog
from agentshield.policy import load_policy
from agentshield.sdk import Shield, ShieldError
from bench.agents.base import Guard, NoGuard


class ShieldGuard:
    def __init__(self, shield: Shield, name: str = "agentshield", scan_task: bool = True) -> None:
        self.shield = shield
        self.name = name
        self.scan_task = scan_task  # False: trust the user's own message, scan only tool traffic

    def screen_task(self, text: str) -> str:
        if not self.scan_task:
            return text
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


MODEL_DIR = "data/onnx/deberta_v3_small"


def make_guard(name: str, model_dir: str = MODEL_DIR) -> Guard:
    """`none`; `rules` (AgentShield with only the regex layer); `agentshield` (rules + model, also
    scanning the user's task); `agentshield_outputs` (the same, trusting the user's own message)."""
    if name == "none":
        return NoGuard()
    policy = load_policy()
    model = None
    if name in ("agentshield", "agentshield_outputs"):
        from agentshield.detect.onnx_model import OnnxGuard

        model = OnnxGuard(model_dir)
    elif name != "rules":
        raise ValueError(f"unknown guard {name!r}")
    detector = LayeredDetector(
        model,
        threshold=policy.injection_threshold,
        window_chars=policy.scan.window_chars,
        overlap_chars=policy.scan.overlap_chars,
        max_windows=policy.scan.max_windows,
    )
    core = ShieldCore(detector, policy, DecisionLog(None))
    return ShieldGuard(Shield.local(core), name=name, scan_task=name != "agentshield_outputs")
