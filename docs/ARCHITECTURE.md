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
