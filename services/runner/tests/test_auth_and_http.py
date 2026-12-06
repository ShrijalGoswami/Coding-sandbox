"""Request signing and the HTTP surface of the runner."""

from __future__ import annotations

import json
import os
import time

from fastapi.testclient import TestClient
from runner.auth import SIGNATURE_HEADER, TIMESTAMP_HEADER, compute_signature, verify_signature

SECRET = "s" * 40


def test_signature_round_trip() -> None:
    ts = str(int(time.time()))
    sig = compute_signature(SECRET, ts, "POST", "/v1/jobs", b"{}")
    assert verify_signature(SECRET, ts, sig, "POST", "/v1/jobs", b"{}", 60)


def test_signature_rejects_tampering_and_staleness() -> None:
    ts = str(int(time.time()))
    sig = compute_signature(SECRET, ts, "POST", "/v1/jobs", b"{}")
    assert not verify_signature(SECRET, ts, sig, "POST", "/v1/jobs", b'{"x":1}', 60)
    assert not verify_signature("other" * 10, ts, sig, "POST", "/v1/jobs", b"{}", 60)
    assert not verify_signature(SECRET, ts, sig, "POST", "/v1/other", b"{}", 60)
    old = str(int(time.time()) - 600)
    old_sig = compute_signature(SECRET, old, "POST", "/v1/jobs", b"{}")
    assert not verify_signature(SECRET, old, old_sig, "POST", "/v1/jobs", b"{}", 60)
    assert not verify_signature(SECRET, None, None, "POST", "/v1/jobs", b"{}", 60)


def _client() -> TestClient:
    from test_sandbox_security import write_manifest

    write_manifest()
    os.environ.update({
        "RUNNER_SHARED_SECRET": SECRET,
        "RUNNER_TASKS_DIR": "/tmp/test-tasks",
        "RUNNER_SANDBOX_ROOT": "/sandbox",
        "RUNNER_TIMEOUT_RUN_SECONDS": "5",
    })
    from runner.main import app

    return TestClient(app)


def _signed(body: bytes) -> dict[str, str]:
    ts = str(int(time.time()))
    return {
        TIMESTAMP_HEADER: ts,
        SIGNATURE_HEADER: compute_signature(SECRET, ts, "POST", "/v1/jobs", body),
        "content-type": "application/json",
    }


def test_http_health_and_auth() -> None:
    with _client() as client:
        health = client.get("/health")
        assert health.status_code == 200 and health.json()["status"] == "ok"
        assert "secret" not in health.text.lower()

        body = json.dumps({
            "run_id": "r1", "task_id": "probe", "mode": "run",
            "files": [{"path": "main.py", "content": "print(6 * 7)"}],
        }).encode()
        assert client.post("/v1/jobs", content=body, headers={"content-type": "application/json"}).status_code == 401

        bad = _signed(body)
        bad[SIGNATURE_HEADER] = "v1=" + "0" * 64
        assert client.post("/v1/jobs", content=body, headers=bad).status_code == 401

        ok = client.post("/v1/jobs", content=body, headers=_signed(body))
        assert ok.status_code == 200, ok.text
        assert ok.json()["stdout"].strip() == "42"

        import base64

        wrapped = json.dumps({"b64": base64.b64encode(body).decode()}).encode()
        ok = client.post("/v1/jobs", content=wrapped, headers=_signed(wrapped))
        assert ok.status_code == 200, ok.text
        assert ok.json()["stdout"].strip() == "42"

        garbage = json.dumps({"b64": "%%%not-base64%%%"}).encode()
        assert client.post("/v1/jobs", content=garbage, headers=_signed(garbage)).status_code == 422

        bad_mode = json.dumps({"run_id": "r2", "task_id": "probe", "mode": "shell", "files": []}).encode()
        assert client.post("/v1/jobs", content=bad_mode, headers=_signed(bad_mode)).status_code == 422
