"""FastAPI dependencies: settings, DB session, registry, runner, session ownership."""

from __future__ import annotations

import hmac

from fastapi import Depends, Header, Request
from sqlalchemy.orm import Session

from .config import Settings, get_settings
from .db import get_db
from .errors import ApiError
from .models import AssessmentSession
from .services.ratelimit import ExecutionLimiter
from .services.runner_client import RunnerClient
from .services.tasks import TaskDefinition, TaskRegistry


def get_registry(request: Request) -> TaskRegistry:
    return request.app.state.registry


def get_limiter(request: Request) -> ExecutionLimiter:
    return request.app.state.limiter


def get_runner(settings: Settings = Depends(get_settings)) -> RunnerClient:
    return RunnerClient(settings)


def get_task(task_id: str, registry: TaskRegistry = Depends(get_registry)) -> TaskDefinition:
    task = registry.get(task_id)
    if task is None:
        raise ApiError(404, "task_not_found", f"Unknown task '{task_id}'.")
    return task


def current_session(
    x_session_id: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> AssessmentSession:
    if not x_session_id:
        raise ApiError(401, "session_required", "Missing X-Session-Id header.")
    sess = db.get(AssessmentSession, x_session_id[:36])
    if sess is None or sess.status != "active":
        raise ApiError(401, "session_invalid", "Unknown or expired session. Start a new assessment.")
    return sess


def optional_session(
    x_session_id: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> AssessmentSession | None:
    if not x_session_id:
        return None
    return db.get(AssessmentSession, x_session_id[:36])


def require_admin(
    x_admin_token: str | None = Header(default=None),
    settings: Settings = Depends(get_settings),
) -> None:
    if not settings.admin_token:
        raise ApiError(404, "not_found", "Evaluator endpoints are disabled.")
    if not x_admin_token or not hmac.compare_digest(x_admin_token, settings.admin_token):
        raise ApiError(403, "forbidden", "Invalid evaluator token.")
