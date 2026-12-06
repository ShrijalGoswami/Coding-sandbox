"""End-to-end smoke test against a running stack (local compose or production).

For every task: open workspace -> run -> test (starter must fail) -> apply the reference solution ->
save -> test (must pass) -> submit -> verify grading via the evaluator endpoint (needs ADMIN_TOKEN).
Also checks a timeout and a stale-revision save. Reference solutions are read from tasks/*/solution
on this machine; they are never sent anywhere except to the API under test.

Usage:
  python scripts/e2e_smoke.py --api http://localhost:8000 --admin-token "$ADMIN_TOKEN"
"""

from __future__ import annotations

import argparse
import base64
import sys
import time
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]


def read_tree(root: Path) -> dict[str, str]:
    return {p.relative_to(root).as_posix(): p.read_text(encoding="utf-8")
            for p in sorted(root.rglob("*")) if p.is_file() and "__pycache__" not in p.parts}


class Smoke:
    def __init__(self, api: str, admin_token: str | None) -> None:
        self.c = httpx.Client(base_url=api.rstrip("/"), timeout=180)
        self.admin = admin_token
        self.failures: list[str] = []
        self.h: dict[str, str] = {}

    def check(self, ok: bool, label: str, detail: str = "") -> None:
        print(f"  {'PASS' if ok else 'FAIL'}  {label}{('  ' + detail) if detail else ''}")
        if not ok:
            self.failures.append(label)

    def save(self, task: str, revision: int, files: dict[str, str]) -> httpx.Response:
        return self.c.put(f"/api/v1/tasks/{task}/workspace", headers=self.h, json={
            "expected_revision": revision, "folders": [],
            # base64 like the web app (ADR-012): the hosting edge firewall blocks raw source in bodies
            "files": [{"path": p, "content_b64": base64.b64encode(c.encode()).decode()} for p, c in files.items()]})

    def run(self) -> int:
        t0 = time.monotonic()
        ready = self.c.get("/ready").json()
        self.check(ready.get("database") and ready.get("runner"), "stack ready", str(ready))
        sid = self.c.post("/api/v1/sessions", json={"display_name": "E2E smoke"}).json()["session_id"]
        self.h = {"X-Session-Id": sid}
        tasks = [t["id"] for t in self.c.get("/api/v1/tasks").json()["items"]]
        self.check(len(tasks) >= 3, "three tasks listed", ", ".join(tasks))

        for task in tasks:
            print(f"\n[{task}]")
            ws = self.c.get(f"/api/v1/tasks/{task}/workspace", headers=self.h).json()
            files = {f["path"]: f["content"] for f in ws["files"]}
            rev = ws["revision"]

            r = self.c.post("/api/v1/runs", headers=self.h, json={"task_id": task, "mode": "run", "workspace_revision": rev}).json()
            self.check(r.get("status") == "completed", "run starter", f"exit={r.get('exit_code')} {r.get('duration_ms')}ms")

            r = self.c.post("/api/v1/runs", headers=self.h, json={"task_id": task, "mode": "test", "workspace_revision": rev}).json()
            t = r.get("tests") or {}
            self.check(t.get("total", 0) > 0 and (t.get("failed", 0) + t.get("errors", 0)) > 0,
                       "starter tests fail", f"{t.get('passed')}/{t.get('total')} passing")

            solution = read_tree(ROOT / "tasks" / task / "solution")
            resp = self.save(task, rev, {**files, **solution})
            self.check(resp.status_code == 200, "save solution", f"HTTP {resp.status_code}")
            rev = resp.json()["revision"]

            stale = self.save(task, rev - 1, files)
            self.check(stale.status_code == 409, "stale save rejected", f"HTTP {stale.status_code}")

            r = self.c.post("/api/v1/runs", headers=self.h, json={"task_id": task, "mode": "test", "workspace_revision": rev}).json()
            t = r.get("tests") or {}
            self.check(t.get("total", 0) > 0 and t.get("failed") == 0 and t.get("errors") == 0,
                       "solution tests pass", f"{t.get('passed')}/{t.get('total')} passing, {r.get('duration_ms')}ms")

            sub = self.c.post("/api/v1/submissions", headers=self.h, json={"task_id": task, "workspace_revision": rev}).json()
            pub = sub.get("public_tests") or {}
            self.check(sub.get("grading_status") == "graded" and pub.get("failed") == 0,
                       "submit + grade", f"public {pub.get('passed')}/{pub.get('total')}")
            if self.admin:
                ev = self.c.get(f"/api/v1/admin/submissions/{sub['submission_id']}", headers={"X-Admin-Token": self.admin}).json()
                hidden = ev.get("hidden_tests") or {}
                self.check(hidden.get("total", 0) > 0 and hidden.get("failed") == 0 and hidden.get("errors") == 0,
                           "hidden tests pass (evaluator view)", f"{hidden.get('passed')}/{hidden.get('total')}")

        # Timeout: replace the debugging task's entry point with an infinite loop.
        print("\n[timeout]")
        task = "debugging-basics"
        ws = self.c.get(f"/api/v1/tasks/{task}/workspace", headers=self.h).json()
        files = {f["path"]: f["content"] for f in ws["files"]}
        resp = self.save(task, ws["revision"], {**files, "main.py": "while True:\n    pass\n"})
        r = self.c.post("/api/v1/runs", headers=self.h, json={"task_id": task, "mode": "run", "workspace_revision": resp.json()["revision"]}).json()
        self.check(r.get("status") == "timed_out", "infinite loop is stopped", f"status={r.get('status')} {r.get('duration_ms')}ms")
        self.check(self.c.get("/health").status_code == 200, "API still responsive after timeout")
        self.c.post(f"/api/v1/tasks/{task}/workspace/reset", headers=self.h)

        print(f"\n{'ALL PASSED' if not self.failures else f'{len(self.failures)} FAILED: ' + ', '.join(self.failures)}"
              f" in {time.monotonic() - t0:.1f}s")
        return 1 if self.failures else 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--api", default="http://localhost:8000")
    parser.add_argument("--admin-token", default=None)
    args = parser.parse_args()
    sys.exit(Smoke(args.api, args.admin_token).run())
