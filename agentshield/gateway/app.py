"""AgentShield gateway API.

Day 0: /health and /scan with the rules baseline.
Day 7 swaps in the ONNX guard model; Day 8 adds tool-output proxying and the policy engine.
"""

from __future__ import annotations

from fastapi import FastAPI
from pydantic import BaseModel, Field

from agentshield import __version__
from agentshield.detect import RulesDetector, ScanResult, Source

app = FastAPI(title="AgentShield", version=__version__)
_detector = RulesDetector()


class ScanRequest(BaseModel):
    text: str = Field(min_length=1, max_length=100_000)
    source: Source = Source.TOOL_OUTPUT


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "version": __version__, "detector": _detector.name}


@app.post("/scan", response_model=ScanResult)
def scan(req: ScanRequest) -> ScanResult:
    return _detector.scan(req.text, req.source)
