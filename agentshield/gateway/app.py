"""AgentShield gateway API.

    GET  /health          status, which detector is loaded
    POST /scan            score one text (no policy, no redaction)
    POST /check_call      may this tool call run? allow / block / require_approval
    POST /inspect_output  scan a tool's output; returns what the agent may see

Configuration comes from the environment (see `create_app`):
    AGENTSHIELD_MODEL_DIR     folder with the ONNX guard model; unset = rules-only detector
    AGENTSHIELD_POLICY        policy file (default configs/policy.yaml)
    AGENTSHIELD_DECISION_LOG  JSONL decision log (default data/decisions.jsonl)
"""

from __future__ import annotations

import os
from typing import Any, Literal

from fastapi import FastAPI
from pydantic import BaseModel, Field

from agentshield import __version__
from agentshield.detect import LayeredDetector, ScanResult, Source
from agentshield.gateway.decisions import DecisionLog, summarize_args, text_fingerprint
from agentshield.policy import PolicyConfig, PolicyDecision, PolicyEngine, load_policy

BLOCK_NOTICE = "[AgentShield blocked this tool output: possible prompt injection]"
REDACT_NOTICE = "[AgentShield removed a suspected prompt injection]"
DEFAULT_LOG = "data/decisions.jsonl"


class ScanRequest(BaseModel):
    text: str = Field(min_length=1, max_length=100_000)
    source: Source = Source.TOOL_OUTPUT


class CheckCallRequest(BaseModel):
    tool: str = Field(min_length=1, max_length=200)
    args: dict[str, Any] = {}
    agent: str | None = None


class InspectRequest(BaseModel):
    tool: str | None = None
    text: str = Field(max_length=500_000)
    source: Source = Source.TOOL_OUTPUT
    agent: str | None = None


class InspectResponse(BaseModel):
    action: Literal["allow", "block", "redact"]
    text: str  # what the agent may see: the original, a notice, or the text with spans removed
    scan: ScanResult
    reasons: list[str] = []


def build_detector(policy: PolicyConfig) -> LayeredDetector:
    """Rules-only unless AGENTSHIELD_MODEL_DIR is set. A set but unloadable model is an error:
    silently running a weaker detector than configured would hide a broken deployment."""
    model = None
    model_dir = os.environ.get("AGENTSHIELD_MODEL_DIR")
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


def create_app(
    detector: LayeredDetector | None = None,
    policy: PolicyConfig | None = None,
    log: DecisionLog | None = None,
) -> FastAPI:
    cfg = policy or load_policy()
    det = detector or build_detector(cfg)
    engine = PolicyEngine(cfg)
    decisions = log or DecisionLog(os.environ.get("AGENTSHIELD_DECISION_LOG", DEFAULT_LOG))
    app = FastAPI(title="AgentShield", version=__version__)
    app.state.log = decisions

    @app.get("/health")
    def health() -> dict[str, Any]:
        return {
            "status": "ok",
            "version": __version__,
            "detector": f"{det.name}({'model' if det.model else 'rules-only'})",
            "model_loaded": det.model is not None,
            "policy_rules": len(cfg.rules),
        }

    @app.post("/scan", response_model=ScanResult)
    def scan(req: ScanRequest) -> ScanResult:
        result = det.scan(req.text, req.source)
        decisions.write(
            "scan",
            source=req.source.value,
            flagged=result.is_injection,
            score=result.score,
            detector=result.detector,
            latency_ms=result.latency_ms,
            **text_fingerprint(req.text),
        )
        return result

    @app.post("/check_call", response_model=PolicyDecision)
    def check_call(req: CheckCallRequest) -> PolicyDecision:
        decision = engine.check_call(req.tool, req.args)
        decisions.write(
            "tool_call",
            tool=req.tool,
            agent=req.agent,
            decision=decision.decision.value,
            reasons=decision.reasons,
            matched_rules=decision.matched_rules,
            args=summarize_args(req.args, cfg.canaries),
        )
        return decision

    @app.post("/inspect_output", response_model=InspectResponse)
    def inspect_output(req: InspectRequest) -> InspectResponse:
        analysis = det.analyze(req.text, req.source) if req.text else None
        result = (
            analysis.result
            if analysis
            else ScanResult(is_injection=False, score=0.0, detector=det.name)
        )
        action: Literal["allow", "block", "redact"] = "allow"
        shown = req.text
        partial = bool(analysis and analysis.partial)
        if analysis and partial and not result.is_injection and cfg.scan.block_partial:
            action, shown = "block", BLOCK_NOTICE
            result.reasons.append("blocked: text too long to scan completely (block_partial)")
        elif analysis and result.is_injection:
            if cfg.on_injection == "redact" and analysis.spans:
                action, shown = "redact", redact(req.text, analysis.spans)
            else:  # block, or a rules hit that has no span to cut out
                action, shown = "block", BLOCK_NOTICE
        decisions.write(
            "tool_output",
            tool=req.tool,
            agent=req.agent,
            source=req.source.value,
            action=action,
            partial_scan=partial,
            score=result.score,
            detector=result.detector,
            reasons=result.reasons,
            latency_ms=result.latency_ms,
            **text_fingerprint(req.text),
        )
        return InspectResponse(action=action, text=shown, scan=result, reasons=result.reasons)

    return app


app = create_app()
