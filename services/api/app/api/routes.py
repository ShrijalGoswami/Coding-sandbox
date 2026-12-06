"""REST routes under /api/v1. Handlers stay thin: validation in schemas, logic in services."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import Settings, get_settings
from ..db import get_db
from ..deps import current_session, get_limiter, get_registry, get_runner, get_task, optional_session, require_admin
from ..errors import ApiError
from ..models import AssessmentSession, Run, Submission
from ..schemas import (
    EvaluatorSubmission,
    FileEntry,
    RunCreate,
    RunList,
    RunOut,
    SessionCreate,
    SessionOut,
    SubmissionCreate,
    SubmissionDetail,
    SubmissionList,
    SubmissionOut,
    TaskDetail,
    TaskList,
    TaskProgress,
    TaskSummary,
    WorkspaceOut,
    WorkspaceSave,
    WorkspaceSaved,
)
from ..services import runs as run_service
from ..services import submissions as submission_service
from ..services import workspaces as workspace_service
from ..services.ratelimit import ExecutionLimiter
from ..services.runner_client import RunnerClient
from ..services.tasks import TaskDefinition, TaskRegistry
from .serializers import run_out, submission_out, workspace_out

router = APIRouter(prefix="/api/v1")


# ---------------------------------------------------------------- sessions
@router.post("/sessions", response_model=SessionOut, status_code=201)
def create_session(body: SessionCreate, db: Session = Depends(get_db)) -> SessionOut:
    name = (body.display_name or "").strip() or None
    sess = AssessmentSession(display_name=name)
    db.add(sess)
    db.commit()
    return SessionOut(session_id=sess.id, display_name=sess.display_name, created_at=sess.created_at)


@router.get("/sessions/me", response_model=SessionOut)
def get_me(sess: AssessmentSession = Depends(current_session)) -> SessionOut:
    return SessionOut(session_id=sess.id, display_name=sess.display_name, created_at=sess.created_at)


# ---------------------------------------------------------------- tasks
def _progress(db: Session, session_id: str, task: TaskDefinition) -> TaskProgress:
    latest_sub = db.scalar(select(Submission).where(Submission.session_id == session_id, Submission.task_id == task.id)
                           .order_by(Submission.submitted_at.desc()).limit(1))
    ws = workspace_service.find(db, session_id, task.id)
    last_test = db.scalar(select(Run).where(Run.session_id == session_id, Run.task_id == task.id, Run.mode == "test",
                                            Run.target.is_(None), Run.status == "completed")
                          .order_by(Run.created_at.desc()).limit(1))
    summary = last_test.test_summary if last_test else None
    passed = summary["passed"] if summary else None
    total = summary["total"] if summary else None
    if latest_sub is not None:
        status = "submitted"
    elif summary and total and summary["failed"] == 0 and summary["errors"] == 0:
        status = "passing"
    elif ws is not None and (ws.revision > 1 or last_test is not None):
        status = "in_progress"
    else:
        status = "not_started"
    return TaskProgress(status=status, revision=ws.revision if ws else None, tests_passed=passed,
                        tests_total=total, last_submitted_at=latest_sub.submitted_at if latest_sub else None)


def _summary(task: TaskDefinition, progress: TaskProgress | None) -> dict:
    return dict(id=task.id, title=task.title, type=task.type, language=task.language, difficulty=task.difficulty,
                estimated_minutes=task.estimated_minutes, summary=task.summary, progress=progress)


@router.get("/tasks", response_model=TaskList)
def list_tasks(registry: TaskRegistry = Depends(get_registry), db: Session = Depends(get_db),
               sess: AssessmentSession | None = Depends(optional_session)) -> TaskList:
    return TaskList(items=[TaskSummary(**_summary(t, _progress(db, sess.id, t) if sess else None))
                           for t in registry.all()])


@router.get("/tasks/{task_id}", response_model=TaskDetail)
def task_detail(task: TaskDefinition = Depends(get_task), db: Session = Depends(get_db),
                sess: AssessmentSession | None = Depends(optional_session)) -> TaskDetail:
    return TaskDetail(
        **_summary(task, _progress(db, sess.id, task) if sess else None),
        version=task.version, instructions=task.instructions, acceptance_criteria=task.acceptance_criteria,
        open_files=task.open_files, run_label=task.run_label, test_label=task.test_label,
        test_target_glob=task.test_target_glob, protected_paths=task.protected_paths,
    )


# ---------------------------------------------------------------- workspace
@router.get("/tasks/{task_id}/workspace", response_model=WorkspaceOut)
def get_workspace(task: TaskDefinition = Depends(get_task), db: Session = Depends(get_db),
                  sess: AssessmentSession = Depends(current_session)) -> WorkspaceOut:
    return workspace_out(workspace_service.get_or_create(db, sess.id, task))


@router.put("/tasks/{task_id}/workspace", response_model=WorkspaceSaved)
def save_workspace(body: WorkspaceSave, task: TaskDefinition = Depends(get_task), db: Session = Depends(get_db),
                   settings: Settings = Depends(get_settings),
                   sess: AssessmentSession = Depends(current_session)) -> WorkspaceSaved:
    files: dict[str, str] = {}
    for f in body.files:
        if f.path in files:
            raise ApiError(422, "duplicate_path", f"Duplicate path: {f.path}")
        files[f.path] = f.content or ""
    ws = workspace_service.save(db, settings, sess.id, task, body.expected_revision, files, body.folders)
    return WorkspaceSaved(revision=ws.revision, saved_at=ws.saved_at)


@router.post("/tasks/{task_id}/workspace/reset", response_model=WorkspaceOut)
def reset_workspace(task: TaskDefinition = Depends(get_task), db: Session = Depends(get_db),
                    sess: AssessmentSession = Depends(current_session)) -> WorkspaceOut:
    return workspace_out(workspace_service.reset(db, sess.id, task))


# ---------------------------------------------------------------- runs
@router.post("/runs", response_model=RunOut, status_code=201)
def create_run(body: RunCreate, registry: TaskRegistry = Depends(get_registry), db: Session = Depends(get_db),
               settings: Settings = Depends(get_settings), runner: RunnerClient = Depends(get_runner),
               limiter: ExecutionLimiter = Depends(get_limiter),
               sess: AssessmentSession = Depends(current_session)) -> RunOut:
    task = get_task(body.task_id, registry)
    run = run_service.create_run(db, settings, runner, limiter, sess.id, task, body.mode, body.target,
                                 body.workspace_revision)
    return run_out(run)


@router.get("/runs/{run_id}", response_model=RunOut)
def get_run(run_id: str, db: Session = Depends(get_db), sess: AssessmentSession = Depends(current_session)) -> RunOut:
    run = db.get(Run, run_id[:36])
    if run is None or run.session_id != sess.id:
        raise ApiError(404, "run_not_found", "Run not found.")
    return run_out(run)


@router.get("/tasks/{task_id}/runs", response_model=RunList)
def list_runs(task: TaskDefinition = Depends(get_task), limit: int = Query(10, ge=1, le=50),
              db: Session = Depends(get_db), sess: AssessmentSession = Depends(current_session)) -> RunList:
    rows = db.scalars(select(Run).where(Run.session_id == sess.id, Run.task_id == task.id)
                      .order_by(Run.created_at.desc()).limit(limit))
    return RunList(items=[run_out(r) for r in rows])


# ---------------------------------------------------------------- submissions
@router.post("/submissions", response_model=SubmissionOut, status_code=201)
def create_submission(body: SubmissionCreate, registry: TaskRegistry = Depends(get_registry),
                      db: Session = Depends(get_db), runner: RunnerClient = Depends(get_runner),
                      limiter: ExecutionLimiter = Depends(get_limiter),
                      sess: AssessmentSession = Depends(current_session)) -> SubmissionOut:
    task = get_task(body.task_id, registry)
    with limiter.slot(sess.id):
        sub = submission_service.submit(db, runner, sess.id, task, body.workspace_revision)
    return submission_out(sub)


@router.get("/tasks/{task_id}/submissions", response_model=SubmissionList)
def list_submissions(task: TaskDefinition = Depends(get_task), db: Session = Depends(get_db),
                     sess: AssessmentSession = Depends(current_session)) -> SubmissionList:
    rows = db.scalars(select(Submission).where(Submission.session_id == sess.id, Submission.task_id == task.id)
                      .order_by(Submission.submitted_at.desc()))
    return SubmissionList(items=[submission_out(s) for s in rows])


@router.get("/submissions/{submission_id}", response_model=SubmissionDetail)
def get_submission(submission_id: str, db: Session = Depends(get_db),
                   sess: AssessmentSession = Depends(current_session)) -> SubmissionDetail:
    sub = db.get(Submission, submission_id[:36])
    if sub is None or sub.session_id != sess.id:
        raise ApiError(404, "submission_not_found", "Submission not found.")
    return SubmissionDetail(**submission_out(sub).model_dump(),
                            files=[FileEntry(path=p, content=c) for p, c in sorted(sub.files_snapshot.items())])


# ---------------------------------------------------------------- evaluator (X-Admin-Token)
def _evaluator_view(db: Session, sub: Submission) -> EvaluatorSubmission:
    sess = db.get(AssessmentSession, sub.session_id)
    return EvaluatorSubmission(
        **submission_out(sub).model_dump(),
        files=[FileEntry(path=p, content=c) for p, c in sorted(sub.files_snapshot.items())],
        session_id=sub.session_id, display_name=sess.display_name if sess else None,
        hidden_tests=sub.hidden_summary, public_test_cases=sub.public_summary, grading_output=sub.grading_output,
    )


@router.get("/admin/submissions", response_model=list[EvaluatorSubmission], dependencies=[Depends(require_admin)])
def admin_list_submissions(limit: int = Query(50, ge=1, le=200), db: Session = Depends(get_db)) -> list[EvaluatorSubmission]:
    rows = db.scalars(select(Submission).order_by(Submission.submitted_at.desc()).limit(limit))
    return [_evaluator_view(db, s) for s in rows]


@router.get("/admin/submissions/{submission_id}", response_model=EvaluatorSubmission,
            dependencies=[Depends(require_admin)])
def admin_get_submission(submission_id: str, db: Session = Depends(get_db)) -> EvaluatorSubmission:
    sub = db.get(Submission, submission_id[:36])
    if sub is None:
        raise ApiError(404, "submission_not_found", "Submission not found.")
    return _evaluator_view(db, sub)


__all__ = ["router"]
