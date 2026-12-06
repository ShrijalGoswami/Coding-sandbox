"""ORM -> response schema conversion."""

from __future__ import annotations

from ..models import Run, Submission, Workspace
from ..schemas import FileEntry, RunOut, SubmissionOut, WorkspaceOut
from ..services.junit import counts


def workspace_out(ws: Workspace) -> WorkspaceOut:
    return WorkspaceOut(
        task_id=ws.task_id, revision=ws.revision, saved_at=ws.saved_at, folders=list(ws.folders or []),
        files=[FileEntry(path=p, content=c) for p, c in sorted(ws.files.items())],
    )


def run_out(run: Run) -> RunOut:
    return RunOut(
        run_id=run.id, task_id=run.task_id, mode=run.mode, target=run.target, status=run.status,
        exit_code=run.exit_code, stdout=run.stdout, stderr=run.stderr, stdout_truncated=run.stdout_truncated,
        stderr_truncated=run.stderr_truncated, duration_ms=run.duration_ms, limits_hit=list(run.limits_hit or []),
        tests=run.test_summary, error_code=run.error_code, workspace_revision=run.workspace_revision,
        created_at=run.created_at, completed_at=run.completed_at,
    )


def submission_out(sub: Submission) -> SubmissionOut:
    return SubmissionOut(
        submission_id=sub.id, task_id=sub.task_id, status=sub.status, grading_status=sub.grading_status,
        workspace_revision=sub.workspace_revision, submitted_at=sub.submitted_at,
        public_tests=counts(sub.public_summary),
    )
