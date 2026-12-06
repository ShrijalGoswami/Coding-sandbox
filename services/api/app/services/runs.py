"""Run orchestration: validate, snapshot the saved workspace, dispatch to the runner, persist bounded output."""

from __future__ import annotations

import fnmatch
import logging

from sqlalchemy.orm import Session

from ..config import Settings
from ..errors import ApiError
from ..models import Run, utcnow
from . import workspaces
from .junit import parse_junit
from .ratelimit import ExecutionLimiter
from .runner_client import RunnerClient, RunnerUnavailable
from .tasks import TaskDefinition

log = logging.getLogger("api.runs")


def _cap(text: str, limit: int) -> tuple[str, bool]:
    return (text, False) if len(text) <= limit else (text[:limit], True)


def create_run(db: Session, settings: Settings, runner: RunnerClient, limiter: ExecutionLimiter,
               session_id: str, task: TaskDefinition, mode: str, target: str | None,
               workspace_revision: int) -> Run:
    ws = workspaces.find(db, session_id, task.id)
    if ws is None:
        raise ApiError(404, "workspace_not_found", "Open the task before running it.")
    if ws.revision != workspace_revision:
        raise ApiError(409, "workspace_revision_conflict", "Save your changes before running.",
                       {"current_revision": ws.revision})
    if mode == "run" and target is not None:
        raise ApiError(422, "invalid_target", "A target is only allowed for test runs.")
    if target is not None and (target not in ws.files or not fnmatch.fnmatch(target, task.test_target_glob)):
        raise ApiError(422, "invalid_target", f"Test target must be an existing file matching {task.test_target_glob}.")

    files = dict(ws.files)
    with limiter.slot(session_id):
        run = Run(session_id=session_id, task_id=task.id, workspace_revision=ws.revision, mode=mode,
                  target=target, status="running")
        db.add(run)
        db.commit()
        try:
            result = runner.execute(run.id, task.id, mode, target, files)
        except RunnerUnavailable as exc:
            run.status = "failed"
            run.error_code = exc.code
            run.stderr = exc.message
            run.completed_at = utcnow()
            db.commit()
            log.warning("run %s failed: %s", run.id, exc.code)
            raise ApiError(503, exc.code, exc.message, {"run_id": run.id}) from exc

    limit = settings.max_stored_output_chars
    run.stdout, out_cut = _cap(result.stdout, limit)
    run.stderr, err_cut = _cap(result.stderr, limit)
    run.stdout_truncated = result.stdout_truncated or out_cut
    run.stderr_truncated = result.stderr_truncated or err_cut
    run.status = result.status if result.status in {"completed", "failed", "timed_out"} else "failed"
    run.exit_code = result.exit_code
    run.duration_ms = result.duration_ms
    run.limits_hit = result.limits_hit
    run.test_summary = parse_junit(result.junit_xml) if mode == "test" else None
    run.completed_at = utcnow()
    db.commit()
    return run
