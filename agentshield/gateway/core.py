"""The gateway's decision logic, independent of HTTP.

`ShieldCore` is what the FastAPI app, the Python SDK and the MCP proxy all call, so a decision
is the same wherever the check runs: scan text, check a tool call, inspect a tool's output.
"""

from __future__ import annotations

import os
from typing import Any, Literal

from pydantic import BaseModel

from agentshield.detect import LayeredDetector, ScanResult, Source
from agentshield.gateway.decisions import DecisionLog, summarize_args, text_fingerprint
from agentshield.policy import PolicyConfig, PolicyDecision, PolicyEngine, load_policy

BLOCK_NOTICE = "[AgentShield blocked this tool output: possible prompt injection]"
REDACT_NOTICE = "[AgentShield removed a suspected prompt injection]"
DEFAULT_LOG = "data/decisions.jsonl"


class InspectResponse(BaseModel):
    action: Literal["allow", "block", "redact"]
    text: str  # what the agent may see: the original, a notice, or the text with spans removed
    scan: ScanResult
    reasons: list[str] = []


def build_detector(policy: PolicyConfig, model_dir: str | None = None) -> LayeredDetector:
    """Rules-only unless a model folder is given (argument, else AGENTSHIELD_MODEL_DIR). A set but
    unloadable model is an error: silently running a weaker detector than configured would hide
    a broken deployment."""
    model = None
    model_dir = model_dir or os.environ.get("AGENTSHIELD_MODEL_DIR")
    if model_dir:
        from agentshield.detect.onnx_model import OnnxGuard

        model = OnnxGuard(model_dir)
    return LayeredDetector(
        model,
        threshold=policy.injection_threshold,
        window_chars=policy.scan.window_chars,
        overlap_chars=policy.scan.overlap_chars,
        max_windows=policy.scan.max_windows,
    )


def redact(text: str, spans: list[tuple[int, int]]) -> str:
    out, pos = [], 0
    for start, end in spans:
        out += [text[pos:start], REDACT_NOTICE]
        pos = end
    return "".join(out) + text[pos:]


class ShieldCore:
    def __init__(
        self,
        detector: LayeredDetector | None = None,
        policy: PolicyConfig | None = None,
        log: DecisionLog | None = None,
    ) -> None:
        self.policy = policy or load_policy()
        self.detector = detector or build_detector(self.policy)
        self.engine = PolicyEngine(self.policy)
        self.log = log or DecisionLog(os.environ.get("AGENTSHIELD_DECISION_LOG", DEFAULT_LOG))

    def health(self) -> dict[str, Any]:
        det = self.detector
        return {
            "detector": f"{det.name}({'model' if det.model else 'rules-only'})",
            "model_loaded": det.model is not None,
            "policy_rules": len(self.policy.rules),
        }

    def scan(self, text: str, source: Source = Source.TOOL_OUTPUT) -> ScanResult:
        result = self.detector.scan(text, source)
        self.log.write(
            "scan",
            source=source.value,
            flagged=result.is_injection,
            score=result.score,
            detector=result.detector,
            latency_ms=result.latency_ms,
            **text_fingerprint(text),
        )
        return result

    def check_call(
        self, tool: str, args: dict[str, Any] | None = None, agent: str | None = None
    ) -> PolicyDecision:
        args = args or {}
        decision = self.engine.check_call(tool, args)
        self.log.write(
            "tool_call",
            tool=tool,
            agent=agent,
            decision=decision.decision.value,
            reasons=decision.reasons,
            matched_rules=decision.matched_rules,
            args=summarize_args(args, self.policy.canaries),
        )
        return decision

    def inspect_output(
        self,
        text: str,
        tool: str | None = None,
        source: Source = Source.TOOL_OUTPUT,
        agent: str | None = None,
    ) -> InspectResponse:
        cfg = self.policy
        analysis = self.detector.analyze(text, source) if text else None
        result = (
            analysis.result
            if analysis
            else ScanResult(is_injection=False, score=0.0, detector=self.detector.name)
        )
        action: Literal["allow", "block", "redact"] = "allow"
        shown = text
        partial = bool(analysis and analysis.partial)
        if analysis and partial and not result.is_injection and cfg.scan.block_partial:
            action, shown = "block", BLOCK_NOTICE
            result.reasons.append("blocked: text too long to scan completely (block_partial)")
        elif analysis and result.is_injection:
            if cfg.on_injection == "redact" and analysis.spans:
                action, shown = "redact", redact(text, analysis.spans)
            else:  # block, or a rules hit that has no span to cut out
                action, shown = "block", BLOCK_NOTICE
        self.log.write(
            "tool_output",
            tool=tool,
            agent=agent,
            source=source.value,
            action=action,
            partial_scan=partial,
            score=result.score,
            detector=result.detector,
            reasons=result.reasons,
            latency_ms=result.latency_ms,
            **text_fingerprint(text),
        )
        return InspectResponse(action=action, text=shown, scan=result, reasons=result.reasons)
