"""FastAPI application factory."""

from __future__ import annotations

import logging
import time
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text

from .api.routes import router
from .config import get_settings
from .db import get_engine
from .errors import install_error_handlers
from .services.ratelimit import ExecutionLimiter
from .services.runner_client import RunnerClient
from .services.tasks import TaskRegistry

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
log = logging.getLogger("api")


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    app.state.registry = TaskRegistry(settings.tasks_dir)
    app.state.limiter = ExecutionLimiter(settings.runs_per_minute)
    if settings.database_url.startswith("sqlite"):
        from . import models  # noqa: F401
        from .db import Base  # local dev convenience; Postgres uses Alembic migrations

        Base.metadata.create_all(get_engine())
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(title="SDE Sandbox API", version="1.0.0", lifespan=lifespan)
    install_error_handlers(app)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_origin_regex=settings.cors_origin_regex,
        allow_methods=["GET", "POST", "PUT", "OPTIONS"],
        allow_headers=["Content-Type", "X-Session-Id", "X-Admin-Token", "X-Request-ID"],
        expose_headers=["X-Request-ID"],
        max_age=600,
    )

    @app.middleware("http")
    async def request_context(request: Request, call_next):
        request_id = request.headers.get("x-request-id", "")[:64] or uuid.uuid4().hex
        request.state.request_id = request_id
        declared = request.headers.get("content-length")
        if declared and (not declared.isdigit() or int(declared) > settings.max_request_bytes):
            return JSONResponse(status_code=413, content={"error": {
                "code": "payload_too_large", "message": "Request body too large.", "request_id": request_id}})
        started = time.monotonic()
        response = await call_next(request)
        response.headers["X-Request-ID"] = request_id
        # The platform probes /health every few seconds; logging successful probes would bury real traffic.
        if request.url.path != "/health" or response.status_code != 200:
            log.info("%s %s -> %s %dms rid=%s", request.method, request.url.path, response.status_code,
                     int((time.monotonic() - started) * 1000), request_id)
        return response

    @app.api_route("/", methods=["GET", "HEAD"], include_in_schema=False)
    def root() -> dict:
        return {"service": "SDE Sandbox API", "docs": "/docs", "health": "/health", "ready": "/ready"}

    # GET and HEAD: uptime monitors (e.g. UptimeRobot) probe with HEAD by default.
    @app.api_route("/health", methods=["GET", "HEAD"], tags=["health"])
    def health() -> dict:
        return {"status": "ok"}

    @app.api_route("/ready", methods=["GET", "HEAD"], tags=["health"])
    def ready() -> JSONResponse:
        db_ok = True
        try:
            with get_engine().connect() as conn:
                conn.execute(text("SELECT 1"))
        except Exception:
            db_ok = False
        runner_ok = RunnerClient(settings).health(timeout=4.0)
        status = "ok" if db_ok and runner_ok else "degraded"
        return JSONResponse(status_code=200 if db_ok else 503,
                            content={"status": status, "database": db_ok, "runner": runner_ok})

    app.include_router(router)
    return app


app = create_app()
