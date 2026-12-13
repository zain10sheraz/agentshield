"""AgentShield gateway API.

    GET  /health          status, which detector is loaded
    POST /scan            score one text (no policy, no redaction)
    POST /check_call      may this tool call run? allow / block / require_approval
    POST /inspect_output  scan a tool's output; returns what the agent may see
    GET  /dashboard       live page of recent decisions (reads the decision log; no auth: keep
                          the gateway on a trusted network)
    GET  /decisions       recent decisions, newest first (?limit=&verdict=)
    GET  /stats           counts and a timeline over a time window (?minutes=)

Configuration comes from the environment (see `create_app`):
    AGENTSHIELD_MODEL_DIR     folder with the ONNX guard model; unset = rules-only detector
    AGENTSHIELD_POLICY        policy file (default configs/policy.yaml)
    AGENTSHIELD_DECISION_LOG  JSONL decision log (default data/decisions.jsonl)
"""

from __future__ import annotations

from typing import Any

from fastapi import FastAPI, Query
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

from agentshield import __version__
from agentshield.detect import LayeredDetector, ScanResult, Source
from agentshield.gateway import dashboard
from agentshield.gateway.core import (
    BLOCK_NOTICE,
    DEFAULT_LOG,
    REDACT_NOTICE,
    InspectResponse,
    ShieldCore,
    build_detector,
    redact,
)
from agentshield.gateway.decisions import DecisionLog
from agentshield.policy import PolicyConfig, PolicyDecision

__all__ = [
    "BLOCK_NOTICE",
    "DEFAULT_LOG",
    "REDACT_NOTICE",
    "app",
    "build_detector",
    "create_app",
    "redact",
]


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


def create_app(
    detector: LayeredDetector | None = None,
    policy: PolicyConfig | None = None,
    log: DecisionLog | None = None,
) -> FastAPI:
    core = ShieldCore(detector, policy, log)
    app = FastAPI(title="AgentShield", version=__version__)
    app.state.log = core.log
    app.state.core = core

    @app.get("/health")
    def health() -> dict[str, Any]:
        return {"status": "ok", "version": __version__, **core.health()}

    @app.post("/scan", response_model=ScanResult)
    def scan(req: ScanRequest) -> ScanResult:
        return core.scan(req.text, req.source)

    @app.post("/check_call", response_model=PolicyDecision)
    def check_call(req: CheckCallRequest) -> PolicyDecision:
        return core.check_call(req.tool, req.args, req.agent)

    @app.post("/inspect_output", response_model=InspectResponse)
    def inspect_output(req: InspectRequest) -> InspectResponse:
        return core.inspect_output(req.text, req.tool, req.source, req.agent)

    @app.get("/decisions")
    def decisions(
        limit: int = Query(100, ge=1, le=1000),
        verdict: str | None = Query(None, pattern="^(allow|redact|approval|block)$"),
    ) -> list[dict[str, Any]]:
        return dashboard.recent(core.log.tail(5000), limit, verdict)

    @app.get("/stats")
    def stats(minutes: int = Query(60, ge=1, le=1440)) -> dict[str, Any]:
        return dashboard.summarize(core.log.tail(50_000), minutes)

    @app.get("/dashboard", response_class=HTMLResponse)
    def dashboard_page() -> str:
        return dashboard.PAGE.read_text(encoding="utf-8")

    return app


app = create_app()
