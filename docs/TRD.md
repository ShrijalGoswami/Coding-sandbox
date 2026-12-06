# Technical Requirements Document (TRD)
## SDE Interactive Coding Sandbox

## 1. Technology baseline

| Layer | Technology | Responsibility |
|---|---|---|
| Web | Next.js + TypeScript | Application shell, task UI, editor workspace |
| Styling | Tailwind CSS | Responsive dark developer interface |
| Editor | Monaco Editor | Code editing, syntax highlighting, tabs integration |
| API | FastAPI + Python | Tasks, workspace, execution orchestration, submissions |
| Database | PostgreSQL (recommended) | Sessions, task metadata, workspace metadata, runs, submissions |
| Runner | Separate restricted worker/container | Execute task-defined commands and tests |
| Local infrastructure | Docker Compose | Reproducible local services |
| Deployment | Vercel for web; Render or equivalent for API/worker | Separate deployable components |

## 2. System boundaries

- Browser is untrusted.
- API is trusted application logic but must treat all submitted paths, file contents, task IDs, and run requests as untrusted input.
- Runner is a separate trust boundary. It receives a bounded job specification and a workspace snapshot.
- Candidate code runs only inside the restricted execution environment.
- Database credentials and deployment secrets are never sent to the browser or runner job environment unless strictly required.

## 3. Frontend requirements

### Application routes (proposed)
- `/` - assessment landing/task selection
- `/workspace/[taskId]` - task workspace

### Workspace components
- `AppShell`
- `TaskInstructionsPanel`
- `FileExplorer`
- `EditorTabs`
- `CodeEditor`
- `BottomPanel`
- `RunControls`
- `TestResults`
- `SaveStatus`
- `SubmitDialog`

### State ownership
- Server state: tasks, workspace snapshots, run metadata, submission metadata.
- Local editor state: open tabs, active tab, unsaved file buffers, panel sizes, current output view.
- Save boundary: send a coherent snapshot with a version/revision to prevent stale writes.
- Do not overwrite newer local edits with an older autosave response.

### Editor behavior
- Map file extensions to Monaco language identifiers.
- Keep one in-memory model per open file path where practical.
- Track dirty state by comparing buffer version/content with last-saved version.
- Confirm before closing a dirty tab.
- Use accessible labels and keyboard focus states.

## 4. Backend requirements

FastAPI modules (proposed):
```text
app/
├── main.py
├── api/
│   ├── routes_tasks.py
│   ├── routes_workspaces.py
│   ├── routes_runs.py
│   └── routes_submissions.py
├── core/
│   ├── config.py
│   ├── security.py
│   └── logging.py
├── models/
├── schemas/
├── services/
│   ├── task_service.py
│   ├── workspace_service.py
│   ├── execution_service.py
│   └── submission_service.py
└── repositories/
```

Requirements:
- Validate all request bodies with Pydantic.
- Use typed response schemas.
- Enforce path normalization and workspace root containment.
- Apply request size limits.
- Use stable error response shapes.
- Add CORS only for configured frontend origins.
- Add health/readiness endpoints.
- Keep execution orchestration separate from API route handlers.

## 5. Runner requirements

- Separate service/container, not imported into or executed in the API process.
- Accept only a known task ID, run mode (`run` or `test`), and a bounded workspace snapshot or workspace reference.
- Resolve allowed commands from server-side task configuration. Never accept an arbitrary shell command from the browser.
- Execute as a non-root user.
- Disable network access for the execution process/container.
- Apply CPU, memory, process-count, disk, wall-clock, and output limits.
- Use a fresh temporary workspace per run.
- Do not mount host directories or the Docker socket into candidate execution.
- Clean up workspace and process tree after completion.
- Return structured result JSON to the API.
- Treat runner output as untrusted text; render as text, never as HTML.

## 6. API contract principles

- REST JSON API under `/api/v1`.
- Use UUIDs for session, run, and submission identifiers.
- Use ISO-8601 UTC timestamps.
- Return explicit `409 Conflict` for stale workspace revision updates.
- Return `413` for oversized payloads, `422` for invalid input, `429` for rate limiting, and `504` for execution timeout where appropriate.
- Execution should have a run ID and status lifecycle: `queued`, `running`, `completed`, `failed`, `timed_out`.

## 7. Persistence requirements

Persist:
- Task metadata/version.
- Candidate assessment session.
- Workspace files or immutable workspace snapshot.
- Workspace revision and last-saved timestamp.
- Execution run metadata and bounded output.
- Submission metadata and submitted file snapshot.

Do not persist arbitrary unbounded execution output. Apply truncation and retention policy.

## 8. Configuration

Environment variables (illustrative):
```env
APP_ENV=development
DATABASE_URL=postgresql+psycopg://...
CORS_ORIGINS=http://localhost:3000
API_BASE_URL=http://localhost:8000
RUNNER_INTERNAL_URL=http://runner:9000
MAX_WORKSPACE_BYTES=1048576
MAX_FILE_BYTES=262144
RUN_TIMEOUT_SECONDS=8
MAX_OUTPUT_BYTES=65536
```

Secrets must be supplied through environment/secret management and excluded from source control. `.env.example` contains placeholders only.

## 9. Quality gates

- Frontend typecheck and lint pass.
- Backend unit tests pass.
- API integration tests pass.
- Runner timeout and resource-limit tests pass.
- Docker Compose builds and starts from a clean checkout.
- No candidate execution path invokes `exec` or `eval` inside FastAPI.
- No host Docker socket is mounted into web, API, or candidate runner.
