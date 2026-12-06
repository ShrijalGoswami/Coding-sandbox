"""Alembic migrations run on SQLite: schema upgrade plus the deployment test-data cleanup (0002)."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

import pytest
import sqlalchemy as sa
from alembic import command
from alembic.config import Config

API_DIR = Path(__file__).resolve().parents[1]


@pytest.fixture()
def alembic_cfg(tmp_path, monkeypatch):
    monkeypatch.chdir(API_DIR)
    url = f"sqlite:///{(tmp_path / 'migrate.db').as_posix()}"
    monkeypatch.setenv("DATABASE_URL", url)
    from app.config import get_settings

    get_settings.cache_clear()
    yield Config(str(API_DIR / "alembic.ini")), sa.create_engine(url)
    get_settings.cache_clear()


def _add_session(conn, sid: str, name: str | None, created: datetime) -> None:
    conn.execute(sa.text("INSERT INTO assessment_sessions (id, display_name, status, created_at) "
                         "VALUES (:id, :name, 'active', :created)"), {"id": sid, "name": name, "created": created})
    conn.execute(sa.text(
        "INSERT INTO workspaces (id, session_id, task_id, task_version, revision, files, folders, created_at, saved_at) "
        "VALUES (:id, :sid, 'debugging-basics', 1, 1, '{}', '[]', :created, :created)"),
        {"id": f"ws-{sid}", "sid": sid, "created": created})
    conn.execute(sa.text(
        "INSERT INTO runs (id, session_id, task_id, workspace_revision, mode, status, stdout, stderr, "
        "stdout_truncated, stderr_truncated, limits_hit, created_at) "
        "VALUES (:id, :sid, 'debugging-basics', 1, 'run', 'completed', '', '', 0, 0, '[]', :created)"),
        {"id": f"run-{sid}", "sid": sid, "created": created})


def test_cleanup_removes_only_deployment_test_sessions(alembic_cfg):
    cfg, engine = alembic_cfg
    command.upgrade(cfg, "0001")
    before = datetime(2026, 12, 6, 9, 0, tzinfo=UTC)
    after = datetime(2026, 12, 8, 9, 0, tzinfo=UTC)
    with engine.begin() as conn:
        _add_session(conn, "smoke", "E2E smoke", before)
        _add_session(conn, "probe", "waf-probe", before)
        _add_session(conn, "candidate", "Ada", before)
        _add_session(conn, "anonymous", None, before)
        _add_session(conn, "later-smoke", "E2E smoke", after)  # created after the cutoff: kept

    command.upgrade(cfg, "head")

    with engine.connect() as conn:
        sessions = {r[0] for r in conn.execute(sa.text("SELECT id FROM assessment_sessions"))}
        workspaces = {r[0] for r in conn.execute(sa.text("SELECT session_id FROM workspaces"))}
        runs = {r[0] for r in conn.execute(sa.text("SELECT session_id FROM runs"))}
    kept = {"candidate", "anonymous", "later-smoke"}
    assert sessions == kept
    assert workspaces == kept
    assert runs == kept
    engine.dispose()
