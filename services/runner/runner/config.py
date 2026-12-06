"""Runner configuration, read once from environment variables (server policy, never from requests)."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


def _int(name: str, default: int) -> int:
    return int(os.environ.get(name, default))


def _bool(name: str, default: bool) -> bool:
    return os.environ.get(name, str(default)).strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class Settings:
    shared_secret: str
    tasks_dir: Path
    sandbox_root: Path
    max_concurrent_jobs: int
    slot_uid_base: int
    queue_wait_seconds: int
    timeout_run_seconds: int
    timeout_test_seconds: int
    timeout_grade_seconds: int
    memory_mb: int
    file_size_mb: int
    max_processes: int
    max_open_files: int
    max_output_bytes: int
    max_report_bytes: int
    max_request_bytes: int
    max_files: int
    max_file_bytes: int
    max_total_bytes: int
    require_seccomp: bool
    signature_max_age_seconds: int

    @property
    def jobs_dir(self) -> Path:
        return self.sandbox_root / "jobs"

    @property
    def out_dir(self) -> Path:
        return self.sandbox_root / "out"

    def timeout_for(self, mode: str) -> int:
        return {
            "run": self.timeout_run_seconds,
            "test": self.timeout_test_seconds,
            "grade": self.timeout_grade_seconds,
        }[mode]


def load_settings() -> Settings:
    secret = os.environ.get("RUNNER_SHARED_SECRET", "")
    if len(secret) < 32:
        raise RuntimeError("RUNNER_SHARED_SECRET must be set to at least 32 characters")
    return Settings(
        shared_secret=secret,
        tasks_dir=Path(os.environ.get("RUNNER_TASKS_DIR", "/app/tasks")),
        sandbox_root=Path(os.environ.get("RUNNER_SANDBOX_ROOT", "/sandbox")),
        max_concurrent_jobs=_int("RUNNER_MAX_CONCURRENT_JOBS", 2),
        slot_uid_base=_int("RUNNER_SLOT_UID_BASE", 20000),
        queue_wait_seconds=_int("RUNNER_QUEUE_WAIT_SECONDS", 20),
        timeout_run_seconds=_int("RUNNER_TIMEOUT_RUN_SECONDS", 10),
        timeout_test_seconds=_int("RUNNER_TIMEOUT_TEST_SECONDS", 20),
        timeout_grade_seconds=_int("RUNNER_TIMEOUT_GRADE_SECONDS", 30),
        memory_mb=_int("RUNNER_MEMORY_MB", 768),
        file_size_mb=_int("RUNNER_FILE_SIZE_MB", 16),
        max_processes=_int("RUNNER_MAX_PROCESSES", 64),
        max_open_files=_int("RUNNER_MAX_OPEN_FILES", 256),
        max_output_bytes=_int("RUNNER_MAX_OUTPUT_BYTES", 65536),
        max_report_bytes=_int("RUNNER_MAX_REPORT_BYTES", 1_048_576),
        max_request_bytes=_int("RUNNER_MAX_REQUEST_BYTES", 4 * 1_048_576),
        max_files=_int("RUNNER_MAX_FILES", 300),
        max_file_bytes=_int("RUNNER_MAX_FILE_BYTES", 524_288),
        max_total_bytes=_int("RUNNER_MAX_TOTAL_BYTES", 2 * 1_048_576),
        require_seccomp=_bool("RUNNER_REQUIRE_SECCOMP", True),
        signature_max_age_seconds=_int("RUNNER_SIGNATURE_MAX_AGE_SECONDS", 60),
    )
