# Architecture
## SDE Interactive Coding Sandbox

## 1. High-level component diagram

```mermaid
flowchart LR
    C[Candidate Browser] --> W[Next.js Web App]
    W -->|HTTPS REST| A[FastAPI API]
    A --> D[(PostgreSQL)]
    A -->|Internal job request| R[Restricted Runner Service]
    R -->|Structured result| A
    A -->|Workspace/task/run/submission data| W
```

The runner is a separate trust boundary. The API orchestrates execution but does not execute candidate code itself.

## 2. Request flows

### Load workspace
1. Browser requests task metadata.
2. API returns task prompt, acceptance criteria, and starter tree.
3. Browser requests candidate workspace.
4. API returns saved workspace revision or initializes it from the task starter snapshot.
5. Frontend opens files in Monaco.

### Save workspace
1. Frontend sends a full or changed-file snapshot with the last known revision.
2. API validates session, paths, file count, file sizes, and total size.
3. API writes the new revision transactionally.
4. API returns the new revision and saved timestamp.
5. Frontend updates saved state only if no newer local edits have occurred.

### Run code/tests
1. Browser requests a run with task ID, mode, and workspace revision/snapshot.
2. API validates that the requested mode is permitted for that task.
3. API creates a run record and sends a bounded job to the private runner service.
4. Runner creates an isolated temporary workspace and runs a server-defined command.
5. Runner returns status, stdout, stderr, exit code, duration, and test summary.
6. API stores bounded run metadata and returns the result to the browser.

### Submit
1. Browser confirms there are no unsaved changes or explicitly saves first.
2. Browser submits task ID and current workspace revision.
3. API stores an immutable snapshot and submission metadata.
4. API returns submission ID and timestamp.

## 3. Trust boundaries

| Boundary | Untrusted input | Required controls |
|---|---|---|
| Browser → API | IDs, paths, file contents, run mode | Schema validation, authorization/session checks, payload limits |
| API → Runner | Workspace snapshot, task/mode | Internal auth, bounded payload, task allowlist |
| Candidate process | Source code, generated files, stdout/stderr | Container/process isolation, quotas, no network, no secrets |
| Runner → API | Output and status | Schema validation, output truncation, treat text as untrusted |

## 4. Recommended deployment topology

- Vercel: Next.js frontend.
- Render or another container platform: FastAPI API.
- Separate private runner service: only internal network access, strict resource limits.
- Managed PostgreSQL: persistent metadata and workspace snapshots.

Important: confirm that the selected hosting provider supports the required isolation primitives. If it cannot provide secure execution isolation, do not run untrusted code there. Use a dedicated sandbox provider or controlled runner infrastructure.

## 5. Failure handling

- Runner unavailable: return a clear `runner_unavailable` result; preserve workspace.
- Timeout: terminate the complete process tree and return `timed_out`.
- Invalid task command: reject before dispatch.
- Database failure: do not report a successful save or submission.
- Browser disconnect: run may complete server-side; allow result polling by run ID.
- Oversized output: truncate with an explicit marker and preserve exit status.

## 6. Architecture constraints

- No Docker socket mounted into the candidate execution container.
- No arbitrary shell command supplied by the client.
- No candidate code executed in FastAPI workers.
- No public route to the runner.
- No candidate-controlled HTML rendering in output panels.

## 7. As built (6 Dec 2026)

Sections 1–6 are the plan. This is what was built and deployed, and where it differs.

```text
Browser ── HTTPS, X-Session-Id ──► FastAPI API ── HMAC-signed HTTPS ──► Runner ──► per-job jail (slot UID,
  (Next.js app served by Vercel)     │  never runs code                   (separate image,  seccomp, rlimits,
                                     ▼                                     manifests only)   wall-clock kill)
                                PostgreSQL: sessions · workspaces · runs · submissions
```

| Topic | As built |
|---|---|
| Hosting | Web on Vercel. API, runner and Postgres on Render's free tier (ADR-007). Locally, `docker compose` with the runner and database on internal networks. |
| Runner reachability | Compose: internal network, no published port, no internet. Render: free services cannot be private, so the runner has a public URL and every route except `/health` requires an HMAC-SHA256 signature (timestamp, method, path, body hash; 60 s window). This replaces constraint 6 "no public route to the runner" on Render only. |
| Isolation primitives | Render runs unprivileged Docker (no gVisor, no extra capabilities beyond `SETUID`/`SETGID`/`CHOWN`, network not configurable). Isolation therefore uses per-slot UIDs, seccomp-BPF (only `AF_UNIX` sockets, no namespaces/ptrace/mount), rlimits, a wall-clock kill of every process of the slot UID, and cleanup as the slot user. Details: [EXECUTION_SECURITY.md §7](EXECUTION_SECURITY.md) and the README. |
| Save | Whole snapshot with `expected_revision`; a stale revision returns `409 workspace_revision_conflict`. File contents are sent as `content_b64` because Render's edge firewall rejects bodies containing source code (ADR-012). |
| Run / test | Synchronous and time-bounded (ADR-009). The run must match the saved revision. The run record is created before dispatch, so a result is still retrievable with `GET /runs/{id}` or the run history after a browser disconnect. |
| Submit | Immutable snapshot, then graded immediately: canonical `tests/` and `pytest.ini` are restored, candidate pytest config files are removed, hidden tests are added. Candidates see public results only; hidden results are evaluator-only (`X-Admin-Token`). |
| Terminal | Maps a fixed set of commands (`run`, `pytest [file]`, `ls`, `cat`, `submit`) to API calls; it is not a shell (ADR-011). |
| Evaluator | Dashboard at `/admin` in the web app, built on `GET /api/v1/admin/submissions`. The token is kept in `sessionStorage` for that tab and sent only as `X-Admin-Token`; candidate files and output are rendered as plain text. |
| Data | Postgres holds all state; the browser keeps only the session ID, unsaved drafts and UI layout in `localStorage`; the runner keeps nothing between jobs. |
