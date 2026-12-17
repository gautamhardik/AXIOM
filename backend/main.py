"""AXIOM web application: JSON/SSE API plus the static frontend."""

from __future__ import annotations

import asyncio
import ipaddress
import logging
import time
from collections import deque
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.types import ASGIApp, Receive, Scope, Send

from backend import __version__
from backend.api.routes import chat, pins
from backend.core.config import settings
from backend.core.store import store
from backend.db.connection import connect_readonly, connect_readwrite
from backend.db.loader import build_facts, facts_ready
from backend.llm.client import llm

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger("axiom")

FRONTEND = Path(__file__).resolve().parents[1] / "public"  # on Vercel the CDN serves it; FastAPI serves it elsewhere
MAX_BODY_BYTES = 64 * 1024

CSP = (
    "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; "
    "font-src 'self'; connect-src 'self'; worker-src 'self' blob:; object-src 'none'; base-uri 'self'; "
    "frame-ancestors 'none'; form-action 'self'"
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    if settings.db_path.exists():
        conn = connect_readwrite(settings.db_path)
        try:
            if not facts_ready(conn):
                logger.info("Building analytics tables (one-time)...")
                build_facts(conn)
        finally:
            conn.close()
    else:
        logger.warning("No database at %s. Run `python -m backend.db.setup` to build it.", settings.db_path)
    logger.info("LLM providers: %s", ", ".join(p.name for p in llm.providers) or "none (offline mode)")

    async def housekeeping() -> None:
        while True:
            try:
                removed = await asyncio.to_thread(store.purge, settings.SESSION_TTL_DAYS)
                if removed:
                    logger.info("Purged %d old conversation turns", removed)
            except Exception:  # noqa: BLE001 - housekeeping must never stop the app
                logger.exception("Turn purge failed")
            await asyncio.sleep(6 * 3600)

    task = asyncio.create_task(housekeeping())
    # A serverless Postgres (Neon free tier) sleeps when idle and takes a moment to wake. Start waking it now,
    # while the visitor is still reading the start screen, so the first question does not wait for it.
    wake = asyncio.create_task(asyncio.to_thread(store.ping)) if store.pg else None
    warm = asyncio.create_task(asyncio.to_thread(_warm_up)) if settings.WARM_UP and settings.db_path.exists() else None
    try:
        yield
    finally:
        task.cancel()
        if wake:
            wake.cancel()
        if warm:
            warm.cancel()


def _warm_up() -> None:
    """Run the start-screen questions once in the background, so the first clicks answer from memory."""
    from backend.engine import parser
    from backend.engine.suggestions import STARTERS
    from backend.tools.registry import run_tool

    t0 = time.perf_counter()
    try:
        info()
        for s in STARTERS:
            plan = parser.parse(s["query"], None).plan
            if plan is not None:
                run_tool(plan.tool, plan.args)
        logger.info("Warm-up done in %.1f s", time.perf_counter() - t0)
    except Exception:  # noqa: BLE001 - warm-up is an optimisation only
        logger.warning("Warm-up skipped", exc_info=True)


def _cache_policy(path: str) -> bytes:
    """Fonts and pinned vendor files rarely change; app code and pages revalidate (ETag) on every load."""
    if path.startswith(("/assets/fonts/", "/assets/vendor/", "/assets/img/")):
        return b"public, max-age=604800"
    if path.startswith("/api/"):
        return b"no-store"
    return b"no-cache"


def _is_https(scope: Scope) -> bool:
    """True when the request reached us over TLS (directly, or through a trusted proxy that says so)."""
    if scope.get("scheme") == "https":
        return True
    if settings.TRUST_PROXY_HEADERS:
        for k, v in scope.get("headers", []):
            if k == b"x-forwarded-proto":
                return v.decode("latin-1").split(",")[-1].strip().lower() == "https"
    return False


class SecurityHeaders:
    def __init__(self, app: ASGIApp):
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        async def send_wrapper(message: dict[str, Any]) -> None:
            if message["type"] == "http.response.start":
                headers = list(message.get("headers", []))
                headers += [
                    (b"x-content-type-options", b"nosniff"),
                    (b"x-frame-options", b"DENY"),
                    (b"referrer-policy", b"strict-origin-when-cross-origin"),
                    (b"permissions-policy", b"camera=(), microphone=(), geolocation=()"),
                    (b"content-security-policy", CSP.encode()),
                ]
                if _is_https(scope):
                    headers.append((b"strict-transport-security", b"max-age=31536000; includeSubDomains"))
                if not any(k.lower() == b"cache-control" for k, _ in headers):
                    headers.append((b"cache-control", _cache_policy(scope.get("path", ""))))
                message["headers"] = headers
            await send(message)

        await self.app(scope, receive, send_wrapper)


class Guard:
    """Innermost safety net: body-size limit and a generic 500 that still passes through SecurityHeaders."""

    def __init__(self, app: ASGIApp, max_body: int = MAX_BODY_BYTES):
        self.app = app
        self.max_body = max_body

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        for k, v in scope.get("headers", []):
            if k == b"content-length" and v.isdigit() and int(v) > self.max_body:
                await JSONResponse({"detail": "Request body too large."}, status_code=413)(scope, receive, send)
                return
        received = 0
        too_big = False

        async def limited_receive() -> dict[str, Any]:
            nonlocal received, too_big
            message = await receive()
            if message["type"] == "http.request":
                received += len(message.get("body", b""))
                if received > self.max_body:
                    too_big = True
                    return {"type": "http.request", "body": b"", "more_body": False}
            return message

        started = False
        replaced = False

        async def tracking_send(message: dict[str, Any]) -> None:
            nonlocal started, replaced
            if replaced:
                return
            if message["type"] == "http.response.start":
                started = True
                if too_big:
                    # A chunked body went over the limit: answer 413 instead of whatever the app made of the cut body.
                    replaced = True
                    await JSONResponse({"detail": "Request body too large."}, status_code=413)(scope, receive, send)
                    return
            await send(message)

        try:
            await self.app(scope, limited_receive, tracking_send)
        except Exception:
            logger.exception("Unhandled error on %s", scope.get("path"))
            if not started:
                await JSONResponse({"detail": "Internal server error."}, status_code=500)(scope, receive, send)


class RateLimit:
    """Sliding-window limit per client IP on /api/ routes (in-memory, single process)."""

    def __init__(self, app: ASGIApp, per_minute: int):
        self.app = app
        self.per_minute = per_minute
        self.hits: dict[str, deque[float]] = {}
        self._last_sweep = time.monotonic()

    def _client(self, scope: Scope) -> str:
        ip = (scope.get("client") or ("local", 0))[0]
        if settings.TRUST_PROXY_HEADERS:
            for k, v in scope.get("headers", []):
                if k == b"x-forwarded-for":
                    # The right-most entry is the one added by the trusted proxy in front of us.
                    ip = v.decode("latin-1").split(",")[-1].strip() or ip
        try:
            addr = ipaddress.ip_address(ip)
            if addr.version == 6:
                return str(ipaddress.ip_network(f"{addr}/64", strict=False))
        except ValueError:
            pass
        return ip

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        # The health probe is not rate limited: a busy shared address must not make the container look unhealthy.
        if scope["type"] != "http" or not scope["path"].startswith("/api/") or scope["path"] == "/api/health" or self.per_minute <= 0:
            await self.app(scope, receive, send)
            return
        now = time.monotonic()
        if now - self._last_sweep > 60 or len(self.hits) > 50_000:
            self.hits = {k: q for k, q in self.hits.items() if q and now - q[-1] < 60}
            self._last_sweep = now
        q = self.hits.setdefault(self._client(scope), deque())
        while q and now - q[0] >= 60:
            q.popleft()
        if len(q) >= self.per_minute:
            retry = max(1, int(60 - (now - q[0])))
            resp = JSONResponse(
                {"detail": "Too many requests. Please wait a moment."}, status_code=429, headers={"Retry-After": str(retry)}
            )
            await resp(scope, receive, send)
            return
        q.append(now)
        await self.app(scope, receive, send)


app = FastAPI(title="AXIOM", version=__version__, lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url="/api/openapi.json")
app.add_middleware(Guard)
app.add_middleware(RateLimit, per_minute=settings.RATE_LIMIT_PER_MINUTE)
if settings.cors_origins:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["GET", "POST", "DELETE"],
        allow_headers=["Content-Type", "X-Workspace-Id"],
        allow_credentials=False,
    )
# Text assets (three.js alone is ~690 KB) are compressed; Starlette leaves event streams uncompressed.
app.add_middleware(GZipMiddleware, minimum_size=1024)
app.add_middleware(SecurityHeaders)

app.include_router(chat.router, prefix="/api/chat", tags=["chat"])
app.include_router(pins.router, prefix="/api/pins", tags=["pins"])


@app.get("/api/health", tags=["meta"])
def health() -> JSONResponse:
    db_ok, detail = True, "ok"
    try:
        conn = connect_readonly()
        try:
            conn.execute("SELECT 1 FROM fact_orders LIMIT 1").fetchone()
        finally:
            conn.close()
    except Exception as e:  # noqa: BLE001 - report any failure as unhealthy
        db_ok, detail = False, type(e).__name__
    store_ok = store.ping()
    db_ok = db_ok and store_ok
    body = {
        "status": "ok" if db_ok else "degraded",
        "version": __version__,
        "database": detail,
        "store": {"backend": store.backend, "ok": store_ok},
        "llm": bool(llm.providers),
    }
    return JSONResponse(body, status_code=200 if db_ok else 503)


@app.get("/api/info", tags=["meta"])
def info() -> dict[str, Any]:
    from backend.engine.suggestions import STARTERS
    from backend.tools.analytics import get_dataset_metadata
    from backend.tools.common import ToolError

    meta: dict[str, Any] = {}
    trends: dict[str, Any] = {}
    if settings.db_path.exists():
        # The dataset does not change while the app runs: compute once, then serve from memory.
        # A slow first attempt (busy machine) returns what is ready instead of failing the page.
        cache = _INFO_CACHE.setdefault(str(settings.db_path), {})
        try:
            if "meta" not in cache:
                cache["meta"] = get_dataset_metadata().rows[0]
            meta = cache["meta"]
            if "trends" not in cache:
                cache["trends"] = _monthly_trends()
            trends = cache["trends"]
        except ToolError:
            logger.warning("dataset summary not ready yet (query deadline); serving a partial /api/info")
    return {"version": __version__, "dataset": meta, "starters": STARTERS, "trends": trends, "llm": bool(llm.providers)}


_INFO_CACHE: dict[str, dict[str, Any]] = {}  # per database file


def _monthly_trends() -> dict[str, Any]:
    """Small monthly series for the start-screen sparklines (Jan 2017 to Aug 2018, the months with full data)."""
    from backend.tools.common import run

    rows, _ = run(
        "SELECT purchase_month AS m, SUM(revenue) AS revenue, COUNT(*) AS orders, AVG(is_late) AS late_rate, "
        "AVG(review_score) AS avg_review FROM fact_orders WHERE status = 'delivered' "
        "AND purchase_month BETWEEN '2017-01' AND '2018-08' GROUP BY purchase_month ORDER BY purchase_month",
        [],
    )
    series: dict[str, Any] = {"months": [r["m"] for r in rows]}
    for key in ("revenue", "orders", "late_rate", "avg_review"):
        series[key] = [round(float(r[key] or 0), 4) for r in rows]
    return series


@app.exception_handler(RequestValidationError)
async def invalid_request(request: Request, exc: RequestValidationError) -> JSONResponse:
    # Do not echo the submitted input back (it may be huge or not encodable).
    errors = [{"loc": [str(x) for x in e.get("loc", [])], "msg": str(e.get("msg", ""))[:200]} for e in exc.errors()[:10]]
    return JSONResponse({"detail": errors}, status_code=422)


if FRONTEND.exists():
    app.mount("/assets", StaticFiles(directory=FRONTEND / "assets"), name="assets")

    @app.api_route("/", methods=["GET", "HEAD"], include_in_schema=False)
    def index() -> FileResponse:
        return FileResponse(FRONTEND / "index.html", headers={"Cache-Control": "no-cache"})
