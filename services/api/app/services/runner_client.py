"""Signed HTTP client for the runner service. The API never executes candidate code itself."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import logging
import time
from dataclasses import dataclass
from typing import Any

import httpx

from ..config import Settings

log = logging.getLogger("api.runner")


def sign(secret: str, method: str, path: str, body: bytes) -> dict[str, str]:
    ts = str(int(time.time()))
    message = f"{ts}\n{method.upper()}\n{path}\n{hashlib.sha256(body).hexdigest()}".encode()
    sig = "v1=" + hmac.new(secret.encode(), message, hashlib.sha256).hexdigest()
    return {"x-runner-timestamp": ts, "x-runner-signature": sig}


class RunnerUnavailable(Exception):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


@dataclass
class RunnerResult:
    status: str
    exit_code: int | None
    stdout: str
    stderr: str
    stdout_truncated: bool
    stderr_truncated: bool
    duration_ms: int
    limits_hit: list[str]
    junit_xml: str | None


class RunnerClient:
    JOBS_PATH = "/v1/jobs"

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.base_url = settings.runner_url.rstrip("/")

    def execute(self, run_id: str, task_id: str, mode: str, target: str | None, files: dict[str, str]) -> RunnerResult:
        payload: dict[str, Any] = {
            "run_id": run_id, "task_id": task_id, "mode": mode, "target": target,
            "files": [{"path": p, "content": c} for p, c in sorted(files.items())],
        }
        # Base64-wrapped: Render's edge firewall in front of the runner rejects bodies containing raw
        # source code (ADR-012). The HMAC signature covers the wrapped bytes as sent.
        body = json.dumps({"b64": base64.b64encode(json.dumps(payload).encode()).decode()}).encode()
        headers = {"content-type": "application/json",
                   **sign(self.settings.runner_shared_secret, "POST", self.JOBS_PATH, body)}
        try:
            resp = httpx.post(self.base_url + self.JOBS_PATH, content=body, headers=headers,
                              timeout=self.settings.runner_http_timeout_seconds)
        except httpx.TimeoutException as exc:
            raise RunnerUnavailable("runner_timeout", "The execution service did not respond in time.") from exc
        except httpx.HTTPError as exc:
            raise RunnerUnavailable("runner_unavailable", "The execution service is unreachable.") from exc
        if resp.status_code == 503:
            code = _error_code(resp) or "runner_busy"
            raise RunnerUnavailable(code, "The execution service is busy or unavailable. Try again shortly.")
        if resp.status_code == 422:
            raise RunnerUnavailable("job_rejected", f"The execution service rejected the job: {_error_message(resp)}")
        if resp.status_code != 200:
            log.error("runner returned HTTP %s: %s", resp.status_code, resp.text[:300])
            raise RunnerUnavailable("runner_error", "The execution service returned an error.")
        data = resp.json()
        return RunnerResult(
            status=data["status"], exit_code=data.get("exit_code"), stdout=data.get("stdout", ""),
            stderr=data.get("stderr", ""), stdout_truncated=bool(data.get("stdout_truncated")),
            stderr_truncated=bool(data.get("stderr_truncated")), duration_ms=int(data.get("duration_ms") or 0),
            limits_hit=list(data.get("limits_hit") or []), junit_xml=data.get("junit_xml"),
        )

    def health(self, timeout: float = 5.0) -> bool:
        try:
            resp = httpx.get(self.base_url + "/health", timeout=timeout)
            return resp.status_code == 200 and resp.json().get("status") == "ok"
        except (httpx.HTTPError, ValueError):
            return False


def _error_code(resp: httpx.Response) -> str | None:
    try:
        return resp.json()["error"]["code"]
    except Exception:
        return None


def _error_message(resp: httpx.Response) -> str:
    try:
        return str(resp.json()["error"]["message"])
    except Exception:
        return resp.text[:200]
