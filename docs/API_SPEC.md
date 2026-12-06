# API Specification (Proposed)
## Base path: `/api/v1`

This contract is a planning baseline. Final schemas should be implemented consistently in Pydantic and TypeScript.

## 0. As built (6 Dec 2026)

Differences from the planning baseline below:
- The session travels in the `X-Session-Id` header (created by `POST /api/v1/sessions`), never in query strings.
- `POST /api/v1/runs` is synchronous and time-bounded (ADR-009). It returns `201` with the finished run; `GET /api/v1/runs/{id}` and `GET /api/v1/tasks/{id}/runs` return history. Modes are `run` and `test`; `test` accepts an optional `target` test file.
- Extra endpoints: `POST /api/v1/tasks/{id}/workspace/reset`, `GET /api/v1/tasks/{id}/submissions`, and evaluator-only `GET /api/v1/admin/submissions[/{id}]` (header `X-Admin-Token`; includes hidden-test results).
- Workspace saves send the full snapshot `{expected_revision, files[], folders[]}`; `409 workspace_revision_conflict` includes `details.current_revision`.
- Interactive OpenAPI docs: `/docs` on the API.

## 1. Common conventions

- JSON request/response bodies.
- UUID identifiers.
- UTC timestamps in ISO-8601.
- Error shape:
```json
{
  "error": {
    "code": "workspace_revision_conflict",
    "message": "The workspace has changed. Reload or merge before saving.",
    "request_id": "uuid"
  }
}
```

## 2. Tasks

### `GET /tasks`
Returns the available tasks.

Response:
```json
{
  "items": [
    {
      "id": "debugging-basics",
      "title": "Debugging Existing Code",
      "summary": "Find and fix defects in a small codebase",
      "language": "python",
      "difficulty": "intermediate"
    }
  ]
}
```

### `GET /tasks/{task_id}`
Returns instructions, acceptance criteria, file tree, and supported actions. Do not expose hidden evaluator tests or private expected solutions.

## 3. Assessment sessions

### `POST /sessions`
Creates an anonymous assessment session if no authentication provider is provided.

Request:
```json
{ "display_name": "Candidate" }
```

Response:
```json
{
  "session_id": "uuid",
  "created_at": "2026-12-06T05:50:00Z"
}
```

The anonymous session approach is a prototype assumption. Production deployment should use authenticated or signed session tokens and explicit authorization.

## 4. Workspace

### `GET /tasks/{task_id}/workspace?session_id={uuid}`
Returns current workspace files and revision. If none exists, initializes from task starter files.

Response:
```json
{
  "task_id": "debugging-basics",
  "revision": 1,
  "files": [
    { "path": "src/main.py", "content": "..." },
    { "path": "tests/test_main.py", "content": "..." }
  ],
  "saved_at": "2026-12-06T05:50:00Z"
}
```

### `PUT /tasks/{task_id}/workspace`
Saves a workspace snapshot.

Request:
```json
{
  "session_id": "uuid",
  "expected_revision": 1,
  "files": [
    { "path": "src/main.py", "content": "..." }
  ]
}
```

Response:
```json
{
  "revision": 2,
  "saved_at": "2026-12-06T05:55:00Z"
}
```

Return `409` if `expected_revision` is stale. Validate every path and size before writing.

## 5. Execution

### `POST /runs`
Request:
```json
{
  "session_id": "uuid",
  "task_id": "debugging-basics",
  "mode": "test",
  "workspace_revision": 2
}
```

The client selects only an allowed mode. The server selects the actual command from task configuration.

Response:
```json
{
  "run_id": "uuid",
  "status": "completed",
  "stdout": "3 passed",
  "stderr": "",
  "exit_code": 0,
  "duration_ms": 420,
  "tests": {
    "total": 3,
    "passed": 3,
    "failed": 0,
    "skipped": 0,
    "cases": [
      { "name": "test_valid_input", "status": "passed", "message": "" }
    ]
  }
}
```

For longer jobs, return `202 Accepted` with `run_id`, then poll `GET /runs/{run_id}`.

### `GET /runs/{run_id}`
Returns run status and final bounded output.

Allowed status values:
- `queued`
- `running`
- `completed`
- `failed`
- `timed_out`

## 6. Submission

### `POST /submissions`
Request:
```json
{
  "session_id": "uuid",
  "task_id": "debugging-basics",
  "workspace_revision": 2
}
```

Response:
```json
{
  "submission_id": "uuid",
  "status": "submitted",
  "submitted_at": "2026-12-06T06:00:00Z"
}
```

### `GET /submissions/{submission_id}`
Returns submission metadata and reviewable file snapshot, subject to session/evaluator authorization.

## 7. Health

- `GET /health` - process liveness.
- `GET /ready` - readiness including database connectivity; do not expose internal secrets or infrastructure details.

## 8. Status and error mapping

| HTTP | Meaning |
|---|---|
| 200 | Successful read/update |
| 201 | Resource created |
| 202 | Run accepted and pending |
| 400 | Invalid operation |
| 401/403 | Missing/insufficient authorization |
| 404 | Unknown resource |
| 409 | Stale revision or invalid state transition |
| 413 | Payload too large |
| 422 | Schema/validation failure |
| 429 | Rate limit exceeded |
| 500 | Unexpected server failure |
| 502/503 | Runner unavailable or failed dependency |
| 504 | Execution timeout |

## 9. Security notes

- Never accept `command`, `shell`, `cwd`, environment variables, or arbitrary runner image from the browser.
- Never trust a client-provided file path.
- Bind every workspace and submission to an authorized session.
- Do not return hidden tests or evaluator-only metadata in public task responses.
