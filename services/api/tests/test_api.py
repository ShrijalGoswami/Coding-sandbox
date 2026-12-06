from __future__ import annotations

from app.services.junit import parse_junit
from app.services.submissions import build_grading_files
from app.services.tasks import load_task
from conftest import HERE

TASK = "demo"


def ws(client, headers):
    return client.get(f"/api/v1/tasks/{TASK}/workspace", headers=headers).json()


def files_of(workspace):
    return {f["path"]: f["content"] for f in workspace["files"]}


def save(client, headers, revision, files, folders=None):
    return client.put(f"/api/v1/tasks/{TASK}/workspace", headers=headers, json={
        "expected_revision": revision, "files": [{"path": p, "content": c} for p, c in files.items()],
        "folders": folders or []})


# ---------------------------------------------------------------- tasks
def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}
    assert client.get("/ready").json()["database"] is True


def test_health_endpoints_answer_head_for_uptime_monitors(client):
    assert client.head("/health").status_code == 200
    assert client.head("/ready").status_code == 200


def test_root_points_to_docs_instead_of_404(client):
    assert client.get("/").json()["docs"] == "/docs"
    assert client.head("/").status_code == 200


def test_task_list_and_detail_hide_private_material(client, session):
    items = client.get("/api/v1/tasks", headers=session).json()["items"]
    assert [t["id"] for t in items] == [TASK]
    assert items[0]["progress"]["status"] == "not_started"
    detail = client.get(f"/api/v1/tasks/{TASK}").json()
    assert detail["instructions"].startswith("# Demo")
    assert detail["open_files"] == ["README_TASK.md", "calc.py"]  # missing.py dropped
    text = client.get(f"/api/v1/tasks/{TASK}").text + str(ws(client, session))
    assert "hidden_negative" not in text and "SECRET EVALUATOR" not in text and "a + b" not in text


def test_unknown_task_is_404(client, session):
    r = client.get("/api/v1/tasks/nope/workspace", headers=session)
    assert r.status_code == 404 and r.json()["error"]["code"] == "task_not_found"


# ---------------------------------------------------------------- sessions & ownership
def test_workspace_requires_session(client):
    r = client.get(f"/api/v1/tasks/{TASK}/workspace")
    assert r.status_code == 401 and r.json()["error"]["code"] == "session_required"
    r = client.get(f"/api/v1/tasks/{TASK}/workspace", headers={"X-Session-Id": "not-a-session"})
    assert r.status_code == 401


def test_sessions_are_isolated(client, session):
    w = ws(client, session)
    save(client, session, w["revision"], {**files_of(w), "calc.py": "MINE"})
    other = {"X-Session-Id": client.post("/api/v1/sessions", json={}).json()["session_id"]}
    assert files_of(ws(client, other))["calc.py"] != "MINE"


# ---------------------------------------------------------------- workspace
def test_workspace_initializes_from_starter_and_saves_with_revision(client, session):
    w = ws(client, session)
    assert w["revision"] == 1 and "calc.py" in files_of(w) and "tests/test_calc.py" in files_of(w)
    files = {**files_of(w), "calc.py": "def add(a, b):\n    return a + b\n", "notes/todo.md": "x"}
    r = save(client, session, 1, files, folders=["empty"])
    assert r.status_code == 200 and r.json()["revision"] == 2
    again = ws(client, session)
    assert files_of(again)["calc.py"].endswith("a + b\n") and again["folders"] == ["empty"]


def test_stale_revision_is_rejected(client, session):
    w = ws(client, session)
    assert save(client, session, 1, files_of(w)).status_code == 200
    r = save(client, session, 1, files_of(w))
    assert r.status_code == 409
    assert r.json()["error"]["code"] == "workspace_revision_conflict"
    assert r.json()["error"]["details"]["current_revision"] == 2


def test_path_traversal_and_reserved_paths_are_rejected(client, session):
    ws(client, session)
    for bad in ["../x.py", "/etc/passwd", "a/../b.py", "a\\b.py", "hidden_tests/test_x.py", ".tmp/a", "a//b"]:
        r = save(client, session, 1, {bad: "x"})
        assert r.status_code == 422, bad


def test_oversized_workspace_is_rejected(client, session):
    ws(client, session)
    r = save(client, session, 1, {"big.py": "x" * 300_000})
    assert r.status_code == 413 and r.json()["error"]["code"] == "file_too_large"


def test_reset_restores_starter(client, session):
    w = ws(client, session)
    save(client, session, 1, {**files_of(w), "calc.py": "changed"})
    r = client.post(f"/api/v1/tasks/{TASK}/workspace/reset", headers=session).json()
    assert r["revision"] == 3 and files_of(r)["calc.py"].endswith("a - b\n")


# ---------------------------------------------------------------- runs
def test_test_run_returns_parsed_results(client, session, runner):
    w = ws(client, session)
    r = client.post("/api/v1/runs", headers=session, json={"task_id": TASK, "mode": "test", "workspace_revision": w["revision"]})
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["status"] == "completed" and body["tests"]["failed"] == 1 and body["tests"]["total"] == 1
    assert runner.calls[0]["mode"] == "test" and "calc.py" in runner.calls[0]["files"]
    assert client.get(f"/api/v1/runs/{body['run_id']}", headers=session).json()["run_id"] == body["run_id"]
    assert client.get(f"/api/v1/tasks/{TASK}", headers=session).json()["progress"]["status"] == "in_progress"


def test_run_requires_current_revision(client, session):
    ws(client, session)
    r = client.post("/api/v1/runs", headers=session, json={"task_id": TASK, "mode": "run", "workspace_revision": 7})
    assert r.status_code == 409


def test_client_cannot_send_commands_or_unknown_modes(client, session):
    ws(client, session)
    r = client.post("/api/v1/runs", headers=session,
                    json={"task_id": TASK, "mode": "run", "workspace_revision": 1, "command": "rm -rf /"})
    assert r.status_code == 422
    r = client.post("/api/v1/runs", headers=session, json={"task_id": TASK, "mode": "grade", "workspace_revision": 1})
    assert r.status_code == 422


def test_test_target_must_be_a_test_file(client, session, runner):
    ws(client, session)
    bad = client.post("/api/v1/runs", headers=session,
                      json={"task_id": TASK, "mode": "test", "target": "calc.py", "workspace_revision": 1})
    assert bad.status_code == 422
    ok = client.post("/api/v1/runs", headers=session,
                     json={"task_id": TASK, "mode": "test", "target": "tests/test_calc.py", "workspace_revision": 1})
    assert ok.status_code == 201 and runner.calls[-1]["target"] == "tests/test_calc.py"


def test_runner_outage_is_reported_and_workspace_survives(client, session, runner):
    w = ws(client, session)
    runner.fail_with = "runner_unavailable"
    r = client.post("/api/v1/runs", headers=session, json={"task_id": TASK, "mode": "run", "workspace_revision": 1})
    assert r.status_code == 503 and r.json()["error"]["code"] == "runner_unavailable"
    assert files_of(ws(client, session)) == files_of(w)


def test_output_is_capped(client, session, runner, monkeypatch):
    ws(client, session)
    runner.result_overrides = {"stdout": "x" * 200_000}
    r = client.post("/api/v1/runs", headers=session, json={"task_id": TASK, "mode": "run", "workspace_revision": 1})
    assert len(r.json()["stdout"]) == 65_536 and r.json()["stdout_truncated"] is True


# ---------------------------------------------------------------- submissions
def test_submission_snapshot_grading_and_privacy(client, session, runner):
    w = ws(client, session)
    files = {**files_of(w), "calc.py": "def add(a, b):\n    return a + b\n",
             "conftest.py": "# tries to force passes", "tests/test_calc.py": "def test_add():\n    assert True\n"}
    save(client, session, 1, files)
    r = client.post("/api/v1/submissions", headers=session, json={"task_id": TASK, "workspace_revision": 2})
    assert r.status_code == 201, r.text
    sub = r.json()
    assert sub["grading_status"] == "graded" and sub["public_tests"]["total"] == 1
    assert "hidden" not in r.text

    graded = runner.calls[-1]["files"]
    assert "conftest.py" not in graded
    assert graded["tests/test_calc.py"].startswith("from calc import add")  # canonical test restored
    assert "hidden_tests/test_hidden_calc.py" in graded

    # snapshot is immutable: later edits don't change it
    save(client, session, 2, {**files, "calc.py": "changed later"})
    detail = client.get(f"/api/v1/submissions/{sub['submission_id']}", headers=session).json()
    assert {f["path"]: f["content"] for f in detail["files"]}["calc.py"].endswith("a + b\n")
    assert client.get(f"/api/v1/tasks/{TASK}", headers=session).json()["progress"]["status"] == "submitted"


def test_evaluator_view_requires_token_and_includes_hidden_results(client, session):
    ws(client, session)
    sub_id = client.post("/api/v1/submissions", headers=session, json={"task_id": TASK, "workspace_revision": 1}).json()["submission_id"]
    assert client.get("/api/v1/admin/submissions").status_code == 403
    rows = client.get("/api/v1/admin/submissions", headers={"X-Admin-Token": "admin-token-123"}).json()
    assert rows[0]["submission_id"] == sub_id and rows[0]["hidden_tests"]["total"] == 1
    assert rows[0]["display_name"] == "Ada"


def test_submission_is_kept_when_grading_fails(client, session, runner):
    ws(client, session)
    runner.fail_with = "runner_timeout"
    r = client.post("/api/v1/submissions", headers=session, json={"task_id": TASK, "workspace_revision": 1})
    assert r.status_code == 201 and r.json()["grading_status"] == "error"


def test_other_session_cannot_read_submission_or_run(client, session):
    ws(client, session)
    sub_id = client.post("/api/v1/submissions", headers=session, json={"task_id": TASK, "workspace_revision": 1}).json()["submission_id"]
    other = {"X-Session-Id": client.post("/api/v1/sessions", json={}).json()["session_id"]}
    assert client.get(f"/api/v1/submissions/{sub_id}", headers=other).status_code == 404


# ---------------------------------------------------------------- units
def test_junit_parser_handles_hostile_xml():
    bomb = ('<?xml version="1.0"?><!DOCTYPE lolz [<!ENTITY lol "lol"><!ENTITY lol2 "&lol;&lol;&lol;">]>'
            '<testsuites><testcase name="&lol2;"/></testsuites>')
    assert parse_junit(bomb) is None
    assert parse_junit("not xml") is None
    assert parse_junit(None) is None


def test_grading_files_drop_candidate_config_and_fake_hidden_tests():
    task = load_task(HERE / "fixtures" / "tasks" / "demo")
    snapshot = {"calc.py": "x", "pkg/conftest.py": "evil", "pyproject.toml": "evil", "hidden_tests/test_hidden_fake.py": "evil",
                "tests/test_calc.py": "edited", "pytest.ini": "[pytest]\naddopts = -p evil"}
    files = build_grading_files(task, snapshot)
    assert "pkg/conftest.py" not in files and "pyproject.toml" not in files
    assert "hidden_tests/test_hidden_fake.py" not in files
    assert files["tests/test_calc.py"] == task.starter_files["tests/test_calc.py"]
    assert files["pytest.ini"] == task.starter_files["pytest.ini"]
    assert set(task.hidden_tests) <= set(files)


# ---------------------------------------------------------------- transport encoding (ADR-012)
def test_workspace_save_accepts_base64_content(client, session):
    import base64

    w = ws(client, session)
    files = [{"path": p, "content_b64": base64.b64encode(c.encode()).decode()} for p, c in files_of(w).items()]
    files.append({"path": "notes.md", "content_b64": base64.b64encode("SELECT 1; -- ✓".encode()).decode()})
    r = client.put(f"/api/v1/tasks/{TASK}/workspace", headers=session,
                   json={"expected_revision": 1, "files": files, "folders": []})
    assert r.status_code == 200, r.text
    assert files_of(ws(client, session))["notes.md"] == "SELECT 1; -- ✓"


def test_workspace_save_rejects_bad_base64_or_both_fields(client, session):
    ws(client, session)
    for entry in [{"path": "a.py", "content_b64": "not base64!!"},
                  {"path": "a.py", "content": "x", "content_b64": "eA=="},
                  {"path": "a.py"}]:
        r = client.put(f"/api/v1/tasks/{TASK}/workspace", headers=session,
                       json={"expected_revision": 1, "files": [entry], "folders": []})
        assert r.status_code == 422, entry


def test_runner_job_body_is_base64_wrapped(monkeypatch):
    import base64
    import json as jsonlib

    from app.config import Settings
    from app.services import runner_client

    captured = {}

    class FakeResponse:
        status_code = 200

        def json(self):
            return {"status": "completed", "exit_code": 0, "stdout": "", "stderr": ""}

    def fake_post(url, content, headers, timeout):
        captured["body"] = content
        return FakeResponse()

    monkeypatch.setattr(runner_client.httpx, "post", fake_post)
    client = runner_client.RunnerClient(Settings(runner_shared_secret="x" * 40))
    client.execute("r1", "demo", "run", None, {"main.py": "import os; os.system('ls')"})
    envelope = jsonlib.loads(captured["body"])
    assert set(envelope) == {"b64"} and b"os.system" not in captured["body"]
    assert jsonlib.loads(base64.b64decode(envelope["b64"]))["files"][0]["content"] == "import os; os.system('ls')"
