from __future__ import annotations

import sys
from pathlib import Path

import pytest

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parent))  # services/api


class FakeRunner:
    """Stands in for the runner service; records every job it receives."""

    def __init__(self) -> None:
        self.calls: list[dict] = []
        self.fail_with: str | None = None
        self.result_overrides: dict = {}

    def execute(self, run_id, task_id, mode, target, files):
        from app.services.runner_client import RunnerResult, RunnerUnavailable

        self.calls.append({"run_id": run_id, "task_id": task_id, "mode": mode, "target": target, "files": dict(files)})
        if self.fail_with:
            raise RunnerUnavailable(self.fail_with, "runner down")
        junit = None
        if mode in {"test", "grade"}:
            cases = ['<testcase classname="tests.test_calc" name="test_add" time="0.01">'
                     '<failure message="assert -1 == 5">detail</failure></testcase>']
            if mode == "grade":
                cases.append('<testcase classname="hidden_tests.test_hidden_calc" name="test_hidden_negative" time="0.01"/>')
            junit = '<?xml version="1.0"?><testsuites><testsuite>' + "".join(cases) + "</testsuite></testsuites>"
        values = dict(status="completed", exit_code=1 if junit else 0, stdout="out", stderr="", stdout_truncated=False,
                      stderr_truncated=False, duration_ms=12, limits_hit=[], junit_xml=junit)
        values.update(self.result_overrides)
        return RunnerResult(**values)

    def health(self, timeout: float = 5.0) -> bool:
        return True


@pytest.fixture()
def runner() -> FakeRunner:
    return FakeRunner()


@pytest.fixture()
def client(tmp_path, runner, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{(tmp_path / 'test.db').as_posix()}")
    monkeypatch.setenv("TASKS_DIR", str(HERE / "fixtures" / "tasks"))
    monkeypatch.setenv("ADMIN_TOKEN", "admin-token-123")
    monkeypatch.setenv("RUNNER_SHARED_SECRET", "x" * 40)
    monkeypatch.setenv("RUNS_PER_MINUTE", "100")
    from app.config import get_settings
    from app.db import reset_engine
    from app.deps import get_runner
    from app.main import create_app
    from fastapi.testclient import TestClient

    get_settings.cache_clear()
    reset_engine()
    app = create_app()
    app.dependency_overrides[get_runner] = lambda: runner
    with TestClient(app) as c:
        yield c
    reset_engine()
    get_settings.cache_clear()


@pytest.fixture()
def session(client) -> dict[str, str]:
    sid = client.post("/api/v1/sessions", json={"display_name": "Ada"}).json()["session_id"]
    return {"X-Session-Id": sid}
