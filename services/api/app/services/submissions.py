"""Submissions: immutable snapshot first, then grading with canonical + hidden tests."""

from __future__ import annotations

import logging
from pathlib import PurePosixPath

from sqlalchemy.orm import Session

from ..errors import ApiError
from ..models import Submission, utcnow
from . import workspaces
from .junit import parse_junit, split_public_hidden
from .runner_client import RunnerClient, RunnerUnavailable
from .tasks import TaskDefinition

log = logging.getLogger("api.submissions")

# Files that could change how pytest collects or reports results.
PYTEST_CONFIG_NAMES = {"conftest.py", "pytest.ini", "pyproject.toml", "setup.cfg", "tox.ini"}


def _is_protected(path: str, protected: list[str]) -> bool:
    return any(path == p or path.startswith(p.rstrip("/") + "/") for p in protected)


def build_grading_files(task: TaskDefinition, snapshot: dict[str, str]) -> dict[str, str]:
    """Candidate code + canonical tests/config + hidden tests. Candidates cannot alter how they are graded."""
    files = {
        path: content
        for path, content in snapshot.items()
        if not _is_protected(path, task.protected_paths)
        and PurePosixPath(path).name not in PYTEST_CONFIG_NAMES
        and not path.startswith("hidden_tests/")
    }
    for path, content in task.starter_files.items():
        if _is_protected(path, task.protected_paths) or PurePosixPath(path).name in PYTEST_CONFIG_NAMES:
            files[path] = content
    files.update(task.hidden_tests)
    return files


def submit(db: Session, runner: RunnerClient, session_id: str, task: TaskDefinition, workspace_revision: int) -> Submission:
    ws = workspaces.find(db, session_id, task.id)
    if ws is None:
        raise ApiError(404, "workspace_not_found", "Open the task before submitting.")
    if ws.revision != workspace_revision:
        raise ApiError(409, "workspace_revision_conflict", "Save your changes before submitting.",
                       {"current_revision": ws.revision})

    submission = Submission(session_id=session_id, task_id=task.id, task_version=task.version,
                            workspace_revision=ws.revision, files_snapshot=dict(ws.files))
    db.add(submission)
    db.commit()  # the snapshot is stored before grading, so a grading failure never loses a submission

    try:
        result = runner.execute(submission.id, task.id, "grade", None, build_grading_files(task, submission.files_snapshot))
    except RunnerUnavailable as exc:
        submission.grading_status = "error"
        submission.grading_output = exc.message
        db.commit()
        log.warning("grading failed for submission %s: %s", submission.id, exc.code)
        return submission

    public, hidden = split_public_hidden(parse_junit(result.junit_xml))
    submission.public_summary = public
    submission.hidden_summary = hidden
    submission.grading_status = "graded" if public is not None else "error"
    submission.grading_output = (result.stdout + "\n" + result.stderr)[-20000:]
    submission.graded_at = utcnow()
    db.commit()
    return submission
