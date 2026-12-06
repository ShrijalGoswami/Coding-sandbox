"""remove sessions created while verifying the first production deploy

Data-only migration. Before the site was shared, the deployment was checked against production with
scripts/e2e_smoke.py (display name "E2E smoke") and a few hand-made probe sessions. This deletes those
sessions and everything that belongs to them (workspaces, runs, submissions), so the evaluator view only
holds real attempts. It matches exact display names created before 7 Dec 2026, so it cannot touch a
later candidate session.

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-06 17:30:00
"""
from datetime import UTC, datetime

import sqlalchemy as sa
from alembic import op

revision = '0002'
down_revision = '0001'
branch_labels = None
depends_on = None

TEST_SESSION_NAMES = ["E2E smoke", "waf-probe", "ray-id", "live-check", "deploy-probe", "debug"]
CREATED_BEFORE = datetime(2026, 12, 7, tzinfo=UTC)


def upgrade() -> None:
    bind = op.get_bind()
    params = {"names": TEST_SESSION_NAMES, "before": CREATED_BEFORE}
    session_ids = sa.text(
        "SELECT id FROM assessment_sessions WHERE display_name IN :names AND created_at < :before"
    ).bindparams(sa.bindparam("names", expanding=True))
    ids = [row[0] for row in bind.execute(session_ids, params)]
    if not ids:
        print("0002: no deployment test sessions to remove")
        return
    removed = {}
    # Children first: ON DELETE CASCADE covers Postgres, explicit deletes keep SQLite consistent too.
    for table in ("submissions", "runs", "workspaces", "assessment_sessions"):
        column = "id" if table == "assessment_sessions" else "session_id"
        stmt = sa.text(f"DELETE FROM {table} WHERE {column} IN :ids").bindparams(
            sa.bindparam("ids", expanding=True))
        removed[table] = bind.execute(stmt, {"ids": ids}).rowcount
    print(f"0002: removed deployment test data {removed}")


def downgrade() -> None:
    # Deleted test data is not restored.
    pass
