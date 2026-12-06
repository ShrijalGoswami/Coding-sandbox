"""Pydantic request/response contracts (mirrored in apps/web/src/lib/types.ts)."""

from __future__ import annotations

import base64
import binascii
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


# ---------- sessions ----------
class SessionCreate(StrictModel):
    display_name: str | None = Field(default=None, max_length=80)


class SessionOut(BaseModel):
    session_id: str
    display_name: str | None
    created_at: datetime


# ---------- tasks ----------
TaskStatus = Literal["not_started", "in_progress", "passing", "submitted"]


class TaskProgress(BaseModel):
    status: TaskStatus
    revision: int | None = None
    tests_passed: int | None = None
    tests_total: int | None = None
    last_submitted_at: datetime | None = None


class TaskSummary(BaseModel):
    id: str
    title: str
    type: str
    language: str
    difficulty: str
    estimated_minutes: int
    summary: str
    progress: TaskProgress | None = None


class TaskList(BaseModel):
    items: list[TaskSummary]


class TaskDetail(TaskSummary):
    version: int
    instructions: str
    acceptance_criteria: list[str]
    open_files: list[str]
    run_label: str
    test_label: str
    test_target_glob: str
    protected_paths: list[str]


# ---------- workspace ----------
class FileEntry(BaseModel):
    path: str = Field(min_length=1, max_length=200)
    content: str


class WorkspaceOut(BaseModel):
    task_id: str
    revision: int
    files: list[FileEntry]
    folders: list[str]
    saved_at: datetime


class FileEntryIn(StrictModel):
    """Inbound file. The web app sends `content_b64` (base64 of UTF-8): Render's edge firewall rejects
    request bodies that contain raw source code, and customers cannot configure it (ADR-012)."""

    path: str = Field(min_length=1, max_length=200)
    content: str | None = None
    content_b64: str | None = None

    @model_validator(mode="after")
    def _decode(self) -> FileEntryIn:
        if (self.content is None) == (self.content_b64 is None):
            raise ValueError("provide exactly one of content or content_b64")
        if self.content_b64 is not None:
            try:
                self.content = base64.b64decode(self.content_b64, validate=True).decode("utf-8")
            except (binascii.Error, UnicodeDecodeError) as exc:
                raise ValueError("content_b64 must be base64-encoded UTF-8") from exc
            self.content_b64 = None
        return self


class WorkspaceSave(StrictModel):
    expected_revision: int = Field(ge=1)
    files: list[FileEntryIn]
    folders: list[str] = Field(default_factory=list)


class WorkspaceSaved(BaseModel):
    revision: int
    saved_at: datetime


# ---------- runs ----------
class TestCase(BaseModel):
    name: str
    classname: str
    status: Literal["passed", "failed", "error", "skipped"]
    message: str = ""
    details: str = ""
    duration_ms: int = 0


class TestSummary(BaseModel):
    total: int
    passed: int
    failed: int
    errors: int
    skipped: int
    cases: list[TestCase]


class RunCreate(StrictModel):
    task_id: str = Field(min_length=1, max_length=64)
    mode: Literal["run", "test"]
    target: str | None = Field(default=None, max_length=200)
    workspace_revision: int = Field(ge=1)


RunStatus = Literal["queued", "running", "completed", "failed", "timed_out"]


class RunOut(BaseModel):
    run_id: str
    task_id: str
    mode: str
    target: str | None
    status: RunStatus
    exit_code: int | None
    stdout: str
    stderr: str
    stdout_truncated: bool
    stderr_truncated: bool
    duration_ms: int | None
    limits_hit: list[str]
    tests: TestSummary | None
    error_code: str | None
    workspace_revision: int
    created_at: datetime
    completed_at: datetime | None


class RunList(BaseModel):
    items: list[RunOut]


# ---------- submissions ----------
class SubmissionCreate(StrictModel):
    task_id: str = Field(min_length=1, max_length=64)
    workspace_revision: int = Field(ge=1)


class TestCounts(BaseModel):
    total: int
    passed: int
    failed: int
    errors: int
    skipped: int


class SubmissionOut(BaseModel):
    submission_id: str
    task_id: str
    status: str
    grading_status: Literal["pending", "graded", "error"]
    workspace_revision: int
    submitted_at: datetime
    public_tests: TestCounts | None


class SubmissionList(BaseModel):
    items: list[SubmissionOut]


class SubmissionDetail(SubmissionOut):
    files: list[FileEntry]


class EvaluatorSubmission(SubmissionDetail):
    session_id: str
    display_name: str | None
    hidden_tests: TestSummary | None
    public_test_cases: TestSummary | None
    grading_output: str
