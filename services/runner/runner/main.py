"""Runner HTTP service. Only the API talks to it; every job request must carry a valid HMAC signature."""

from __future__ import annotations

import base64
import binascii
import json
import logging
import time
from contextlib import asynccontextmanager
from typing import Literal

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, ValidationError

from .auth import SIGNATURE_HEADER, TIMESTAMP_HEADER, verify_signature
from .config import load_settings
from .manifests import load_manifests
from .sandbox import JobFile, JobRejected, RunnerBusy, Sandbox

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
log = logging.getLogger("runner")


class FileIn(BaseModel):
    path: str = Field(min_length=1, max_length=200)
    content: str


class JobRequest(BaseModel):
    run_id: str = Field(min_length=1, max_length=64)
    task_id: str = Field(min_length=1, max_length=64)
    mode: Literal["run", "test", "grade"]
    target: str | None = Field(default=None, max_length=200)
    files: list[FileIn]


def _error(status: int, code: str, message: str) -> JSONResponse:
    return JSONResponse(status_code=status, content={"error": {"code": code, "message": message}})


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = load_settings()
    sandbox = Sandbox(settings, load_manifests(settings.tasks_dir))
    sandbox.prepare_dirs()
    caps = await sandbox.self_test()
    log.info("sandbox self-test: %s (ready=%s, tasks=%s)", caps, sandbox.ready, sorted(sandbox.manifests))
    app.state.settings = settings
    app.state.sandbox = sandbox
    yield


app = FastAPI(title="SDE Sandbox Runner", docs_url=None, redoc_url=None, openapi_url=None, lifespan=lifespan)


@app.get("/health")
async def health(request: Request) -> JSONResponse:
    # Always 200 (liveness) so a host where the sandbox self-test fails still deploys and reports *why*;
    # job requests are refused while status is "degraded".
    sandbox: Sandbox = request.app.state.sandbox
    return JSONResponse(
        status_code=200,
        content={
            "status": "ok" if sandbox.ready else "degraded",
            "sandbox": sandbox.capabilities,
            "slots": sandbox.settings.max_concurrent_jobs,
        },
    )


@app.post("/v1/jobs")
async def create_job(request: Request) -> JSONResponse:
    settings = request.app.state.settings
    sandbox: Sandbox = request.app.state.sandbox

    declared = request.headers.get("content-length")
    if declared is not None and (not declared.isdigit() or int(declared) > settings.max_request_bytes):
        return _error(413, "payload_too_large", "job payload too large")
    body = await request.body()
    if len(body) > settings.max_request_bytes:
        return _error(413, "payload_too_large", "job payload too large")

    if not verify_signature(
        settings.shared_secret,
        request.headers.get(TIMESTAMP_HEADER),
        request.headers.get(SIGNATURE_HEADER),
        "POST",
        request.url.path,
        body,
        settings.signature_max_age_seconds,
    ):
        return _error(401, "unauthorized", "missing or invalid request signature")

    if not sandbox.ready:
        return _error(503, "sandbox_unavailable", "sandbox self-test failed on this host")

    try:
        # The API base64-wraps the job (ADR-012); plain JSON is still accepted for local tools.
        envelope = json.loads(body)
        raw = base64.b64decode(envelope["b64"], validate=True) if isinstance(envelope, dict) and "b64" in envelope else body
        job = JobRequest.model_validate_json(raw)
    except ValidationError as exc:  # before ValueError: pydantic's ValidationError subclasses it
        return _error(422, "invalid_job", exc.errors()[0].get("msg", "invalid job"))
    except (ValueError, binascii.Error):
        return _error(422, "invalid_job", "job body must be JSON, optionally base64-wrapped")

    started = time.monotonic()
    try:
        result = await sandbox.execute(
            job.task_id, job.mode, job.target, [JobFile(f.path, f.content) for f in job.files]
        )
    except JobRejected as exc:
        return _error(422, "invalid_job", str(exc))
    except RunnerBusy:
        return _error(503, "runner_busy", "all execution slots are busy, try again shortly")

    log.info(
        "job run_id=%s task=%s mode=%s status=%s exit=%s duration_ms=%s limits=%s total_ms=%s",
        job.run_id, job.task_id, job.mode, result.status, result.exit_code, result.duration_ms,
        ",".join(result.limits_hit) or "-", int((time.monotonic() - started) * 1000),
    )
    return JSONResponse(
        content={
            "status": result.status,
            "exit_code": result.exit_code,
            "stdout": result.stdout,
            "stderr": result.stderr,
            "stdout_truncated": result.stdout_truncated,
            "stderr_truncated": result.stderr_truncated,
            "duration_ms": result.duration_ms,
            "limits_hit": result.limits_hit,
            "junit_xml": result.junit_xml,
        }
    )
