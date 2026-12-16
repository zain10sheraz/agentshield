"""AgentShield gateway API.

    GET  /health          status, which detector is loaded, whether API keys are required
    GET  /metrics         Prometheus counters and latency histogram (API key when keys are on)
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
    AGENTSHIELD_API_KEYS      comma-separated `name:key` (keys >= 16 chars); set = agent endpoints
                              need `Authorization: Bearer <key>` or `X-API-Key`; unset = open
    AGENTSHIELD_RATE_LIMIT    requests per minute per key / client address (default 600, 0 = off)
"""

from __future__ import annotations

import logging
import math
import time
from collections.abc import Awaitable, Callable
from typing import Any
from urllib.parse import parse_qs

from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.responses import (
    HTMLResponse,
    JSONResponse,
    PlainTextResponse,
    RedirectResponse,
    Response,
)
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
from agentshield.gateway.security import MAX_BODY_BYTES, ApiKeys, Metrics, RateLimiter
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
    keys: ApiKeys | None = None,
    limiter: RateLimiter | None = None,
) -> FastAPI:
    core = ShieldCore(detector, policy, log)
    keys = ApiKeys.from_env() if keys is None else keys
    limiter = RateLimiter.from_env() if limiter is None else limiter
    metrics = Metrics()
    key_failures = LoginThrottle(limit=20)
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
    app.state.metrics = metrics
    known_paths = {"/health", "/metrics", "/scan", "/check_call", "/inspect_output"}

    @app.middleware("http")
    async def guard_and_measure(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        """Refuse oversized bodies before they are read, and count every request."""
        started = time.perf_counter()
        declared = request.headers.get("content-length")
        if request.method == "POST" and declared is None and "transfer-encoding" in request.headers:
            response: Response = JSONResponse({"detail": "Content-Length required"}, 411)
        elif declared is not None and (not declared.isdigit() or int(declared) > MAX_BODY_BYTES):
            response = JSONResponse({"detail": f"body over {MAX_BODY_BYTES} bytes"}, 413)
        else:
            response = await call_next(request)
        path = request.url.path if request.url.path in known_paths else "other"
        metrics.request(path, response.status_code, (time.perf_counter() - started) * 1000)
        return response

    def agent_api(request: Request) -> str:
        """Who is calling: check the API key (when keys are on), then the rate limit."""
        who = request.client.host if request.client else "unknown"
        if keys.enabled:
            header = request.headers.get("authorization", "")
            presented = header[7:].strip() if header[:7].lower() == "bearer " else None
            presented = presented or request.headers.get("x-api-key")
            if not key_failures.allowed(who):
                raise HTTPException(429, "too many failed attempts", headers={"Retry-After": "60"})
            name = keys.check(presented)
            if name is None:
                key_failures.fail(who)
                raise HTTPException(
                    401, "missing or invalid API key", headers={"WWW-Authenticate": "Bearer"}
                )
            who = f"key:{name}"
        wait = limiter.allow(who)
        if wait:
            raise HTTPException(
                429, "rate limit exceeded", headers={"Retry-After": str(math.ceil(wait))}
            )
        return who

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
        return {
            "status": "ok",
            "version": __version__,
            "auth": "api-key" if keys.enabled else "open",
            "rate_limit_per_minute": limiter.per_minute,
            **core.health(),
        }

    @app.get("/metrics", dependencies=[Depends(agent_api)])
    def metrics_page() -> PlainTextResponse:
        return PlainTextResponse(metrics.render(), media_type="text/plain; version=0.0.4")

    @app.post("/scan", response_model=ScanResult, dependencies=[Depends(agent_api)])
    def scan(req: ScanRequest) -> ScanResult:
        result = core.scan(req.text, req.source)
        metrics.decision("scan", "flagged" if result.is_injection else "clean")
        return result

    @app.post("/check_call", response_model=PolicyDecision, dependencies=[Depends(agent_api)])
    def check_call(req: CheckCallRequest) -> PolicyDecision:
        decision = core.check_call(req.tool, req.args, req.agent)
        metrics.decision("check_call", decision.decision.value)
        return decision

    @app.post("/inspect_output", response_model=InspectResponse, dependencies=[Depends(agent_api)])
    def inspect_output(req: InspectRequest) -> InspectResponse:
        response = core.inspect_output(req.text, req.tool, req.source, req.agent)
        metrics.decision("inspect_output", response.action)
        return response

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
        # `Secure` whenever the browser reached us over TLS (directly or through a proxy)
        secure = (
            request.url.scheme == "https"
            or request.headers.get("x-forwarded-proto", "").lower() == "https"
        )
        response.set_cookie(
            COOKIE,
            auth.issue(),
            max_age=auth.ttl,
            httponly=True,
            samesite="lax",
            secure=secure,
            path="/",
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
