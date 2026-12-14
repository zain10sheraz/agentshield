"""AgentShield gateway API.

    GET  /health          status, which detector is loaded
    POST /scan            score one text (no policy, no redaction)
    POST /check_call      may this tool call run? allow / block / require_approval
    POST /inspect_output  scan a tool's output; returns what the agent may see
    GET  /                landing page          GET /about    project page
    GET  /login, POST /login, POST /logout   web sign-in (see `agentshield.gateway.auth`)
    GET  /dashboard       live page of recent decisions (needs sign-in)
    GET  /decisions       recent decisions, newest first (?limit=&verdict=; needs sign-in)
    GET  /stats           counts and a timeline over a time window (?minutes=; needs sign-in)

Configuration comes from the environment (see `create_app`):
    AGENTSHIELD_MODEL_DIR     folder with the ONNX guard model; unset = rules-only detector
    AGENTSHIELD_POLICY        policy file (default configs/policy.yaml)
    AGENTSHIELD_DECISION_LOG  JSONL decision log (default data/decisions.jsonl)
    DASHBOARD_USER / DASHBOARD_PASSWORD / DASHBOARD_SECRET   web sign-in (password: random if unset)
"""

from __future__ import annotations

import logging
from typing import Any
from urllib.parse import parse_qs

from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response
from pydantic import BaseModel, Field

from agentshield import __version__
from agentshield.detect import LayeredDetector, ScanResult, Source
from agentshield.gateway import dashboard, pages
from agentshield.gateway.auth import COOKIE, Auth, LoginThrottle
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


logger = logging.getLogger("agentshield.gateway")


def create_app(
    detector: LayeredDetector | None = None,
    policy: PolicyConfig | None = None,
    log: DecisionLog | None = None,
    auth: Auth | None = None,
) -> FastAPI:
    core = ShieldCore(detector, policy, log)
    if auth is None:
        auth, generated = Auth.from_env()
        if generated:
            logger.warning(
                "dashboard sign-in: user=%s password=%s "
                "(set DASHBOARD_PASSWORD to choose your own)",
                auth.user,
                generated,
            )
    throttle = LoginThrottle()
    app = FastAPI(title="AgentShield", version=__version__)
    app.state.log = core.log
    app.state.core = core
    app.state.auth = auth

    def signed_in(request: Request) -> bool:
        return auth.valid(request.cookies.get(COOKIE))

    def require_session(request: Request) -> None:
        if not signed_in(request):
            raise HTTPException(status_code=401, detail="sign in at /login")

    def html(body: str, status: int = 200) -> HTMLResponse:
        return HTMLResponse(
            body,
            status_code=status,
            headers={
                "Content-Security-Policy": pages.CSP,
                "X-Content-Type-Options": "nosniff",
                "X-Frame-Options": "DENY",
                "Referrer-Policy": "no-referrer",
                "Cache-Control": "no-store",
            },
        )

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

    @app.get("/decisions", dependencies=[Depends(require_session)])
    def decisions(
        limit: int = Query(100, ge=1, le=1000),
        verdict: str | None = Query(None, pattern="^(allow|redact|approval|block)$"),
    ) -> list[dict[str, Any]]:
        return dashboard.recent(core.log.tail(5000), limit, verdict)

    @app.get("/stats", dependencies=[Depends(require_session)])
    def stats(minutes: int = Query(60, ge=1, le=1440)) -> dict[str, Any]:
        return dashboard.summarize(core.log.tail(50_000), minutes)

    @app.get("/", response_class=HTMLResponse)
    def landing(request: Request) -> HTMLResponse:
        return html(pages.render("landing", "home", signed_in(request)))

    @app.get("/about", response_class=HTMLResponse)
    def about(request: Request) -> HTMLResponse:
        return html(pages.render("about", "about", signed_in(request)))

    @app.get("/static/site.css")
    def stylesheet() -> Response:
        return Response(
            pages.stylesheet(), media_type="text/css", headers={"Cache-Control": "max-age=300"}
        )

    @app.get("/login", response_model=None)
    def login_form(request: Request) -> Response:
        if signed_in(request):
            return RedirectResponse("/dashboard", status_code=303)
        return html(pages.login_page())

    @app.post("/login", response_model=None)
    async def login(request: Request) -> Response:
        who = request.client.host if request.client else "unknown"
        if not throttle.allowed(who):
            return html(pages.login_page("Too many attempts. Wait a minute and try again."), 429)
        form = parse_qs((await request.body())[:4096].decode("utf-8", "replace"))
        user = form.get("username", [""])[0]
        password = form.get("password", [""])[0]
        if not auth.check(user, password):
            throttle.fail(who)
            return html(pages.login_page("Wrong username or password."), 401)
        throttle.reset(who)
        response = RedirectResponse("/dashboard", status_code=303)
        response.set_cookie(
            COOKIE, auth.issue(), max_age=auth.ttl, httponly=True, samesite="lax", path="/"
        )
        return response

    @app.post("/logout", response_model=None)
    def logout() -> Response:
        response = RedirectResponse("/", status_code=303)
        response.delete_cookie(COOKIE, path="/")
        return response

    @app.get("/dashboard", response_model=None)
    def dashboard_page(request: Request) -> Response:
        if not signed_in(request):
            return RedirectResponse("/login", status_code=303)
        return html(pages.render("dashboard", "dashboard", True))

    return app


app = create_app()
