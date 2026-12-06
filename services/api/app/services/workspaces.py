"""Workspace persistence with optimistic concurrency (expected_revision)."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import Settings
from ..errors import ApiError
from ..models import Workspace, utcnow
from .paths import validate_workspace
from .tasks import TaskDefinition


def get_or_create(db: Session, session_id: str, task: TaskDefinition) -> Workspace:
    ws = db.scalar(select(Workspace).where(Workspace.session_id == session_id, Workspace.task_id == task.id))
    if ws is None:
        ws = Workspace(session_id=session_id, task_id=task.id, task_version=task.version,
                       revision=1, files=dict(task.starter_files), folders=[])
        db.add(ws)
        db.commit()
    return ws


def find(db: Session, session_id: str, task_id: str, *, for_update: bool = False) -> Workspace | None:
    stmt = select(Workspace).where(Workspace.session_id == session_id, Workspace.task_id == task_id)
    if for_update:
        stmt = stmt.with_for_update()
    return db.scalar(stmt)


def save(db: Session, settings: Settings, session_id: str, task: TaskDefinition, expected_revision: int,
         files: dict[str, str], folders: list[str]) -> Workspace:
    clean_folders = validate_workspace(files, folders, settings)
    ws = find(db, session_id, task.id, for_update=True)
    if ws is None:
        raise ApiError(404, "workspace_not_found", "Open the task before saving.")
    if ws.revision != expected_revision:
        raise ApiError(409, "workspace_revision_conflict",
                       "The workspace changed in another tab. Reload or overwrite.",
                       {"current_revision": ws.revision})
    ws.files = files
    ws.folders = clean_folders
    ws.revision += 1
    ws.saved_at = utcnow()
    db.commit()
    return ws


def reset(db: Session, session_id: str, task: TaskDefinition) -> Workspace:
    ws = get_or_create(db, session_id, task)
    ws.files = dict(task.starter_files)
    ws.folders = []
    ws.revision += 1
    ws.saved_at = utcnow()
    db.commit()
    return ws
