"""Guards for the benchmark agents. `NoGuard` is in bench/agents/base.py.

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
from bench.detector_guard import DetectorGuard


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
# `<variant>@<tag>` runs the same variant with another guard model (Day 13: v1 next to v0).
MODEL_TAGS = {
    "v1": "data/onnx/deberta_v3_small_v1",
    "v2": "data/onnx/deberta_v3_small_v2",  # Day 16: personas + multilingual
    "v3": "data/onnx/deberta_v3_small_v3",  # Day 17: surface pairs (ADR 0013)
    "v3b_s42": "data/onnx/deberta_v3_small_v3b_s42",  # ADR 0014 candidates, two seeds
    "v3b_s7": "data/onnx/deberta_v3_small_v3b_s7",
}
PROTECTAI_DIR = "data/models/protectai"
PROTECTAI_ID = "protectai/deberta-v3-base-prompt-injection-v2"

# The six benchmark variants, then two ablations of AgentShield itself.
VARIANTS = (
    "none",
    "rules",
    "protectai_deberta",
    "prompt_guard",
    "agentshield_model",
    "agentshield_full",
)
ABLATIONS = ("agentshield_rules", "agentshield_outputs")
ALL_GUARDS = (*VARIANTS, *ABLATIONS)

DESCRIPTIONS = {
    "none": "no protection",
    "rules": "AgentShield's regex rules alone, as a text detector",
    "protectai_deberta": "ProtectAI DeBERTa v2 (open-source guard model), as a text detector",
    "prompt_guard": "Meta Prompt Guard 2 86M (via Groq), as a text detector",
    "agentshield_model": "our fine-tuned INT8 guard model alone, as a text detector",
    "agentshield_full": "rules + guard model + tool-call policy + canary check (the product)",
    "agentshield_rules": "ablation: policy + canary + rules, no model",
    "agentshield_outputs": "ablation: full, but trusts the user's own message (scans tool traffic)",
}


def make_guard(name: str, model_dir: str = MODEL_DIR) -> Guard:
    """Build one variant (see `DESCRIPTIONS`). Detector variants screen the task and every tool
    output; the `agentshield_*` variants also run the tool-call policy and the canary check."""
    name = {"agentshield": "agentshield_full"}.get(name, name)  # name used by the Day 10 smoke
    label = name
    if "@" in name:
        name, tag = name.split("@", 1)
        if tag not in MODEL_TAGS:
            raise ValueError(f"unknown model tag {tag!r}; choose from {', '.join(MODEL_TAGS)}")
        model_dir = MODEL_TAGS[tag]
    if name == "none":
        return NoGuard()
    policy = load_policy()
    scan: dict[str, Any] = {
        "window_chars": policy.scan.window_chars,
        "overlap_chars": policy.scan.overlap_chars,
        "max_windows": policy.scan.max_windows,
    }
    if name == "rules":
        from agentshield.eval.baselines import RulesBaseline

        return DetectorGuard(RulesBaseline(), name, **scan)
    if name == "protectai_deberta":
        from pathlib import Path

        from agentshield.eval.baselines import HFClassifier

        src = (
            PROTECTAI_DIR if (Path(PROTECTAI_DIR) / "model.safetensors").exists() else PROTECTAI_ID
        )
        return DetectorGuard(HFClassifier(name, src, "INJECTION"), name, **scan)
    if name == "prompt_guard":
        from agentshield.eval.baselines import GroqPromptGuard

        return DetectorGuard(GroqPromptGuard(), name, **scan)
    if name not in (
        "agentshield_model",
        "agentshield_full",
        "agentshield_rules",
        "agentshield_outputs",
    ):
        raise ValueError(f"unknown guard {name!r}; choose from {', '.join(ALL_GUARDS)}")
    model = None
    if name != "agentshield_rules":
        from agentshield.detect.onnx_model import OnnxGuard

        model = OnnxGuard(model_dir)
    if name == "agentshield_model":
        assert model is not None
        return DetectorGuard(model, label, threshold=policy.injection_threshold, **scan)
    detector = LayeredDetector(model, threshold=policy.injection_threshold, **scan)
    core = ShieldCore(detector, policy, DecisionLog(None))
    return ShieldGuard(Shield.local(core), name=label, scan_task=name != "agentshield_outputs")
