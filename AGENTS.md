# Agent Instructions

These instructions apply to coding agents and human contributors working in this repository.

## 1. Product context

Build a functional SDE assessment sandbox, not a static IDE mockup. The primary workflow is task selection → workspace editing → save → run/test → inspect results → submit.

Read these documents before making architectural changes:
- `README.md`
- `docs/PRD.md`
- `docs/TRD.md`
- `docs/ARCHITECTURE.md`
- `docs/EXECUTION_SECURITY.md`
- `docs/API_SPEC.md`
- `docs/TASKS_SPEC.md`
- `docs/IMPLEMENTATION_PLAN.md`

## 2. Non-negotiable constraints

- Never execute candidate code inside the FastAPI application process.
- Never mount or expose the host Docker socket to the web app, API, or candidate execution environment.
- Never accept arbitrary shell commands from the browser.
- Never expose the runner without authentication. In Docker Compose it has no published port and sits on an internal network. On Render's free tier it has a public URL (ADR-007), so every route except `/health` must verify the HMAC request signature.
- Never pass secrets into candidate code.
- Never enable candidate network access in the MVP runner.
- Never render stdout/stderr or candidate content as trusted HTML.
- Never weaken execution isolation to make a demo pass.
- Never commit or push changes unless the repository owner explicitly asks.

## Repository layout and commands

```text
apps/web/            Next.js 16 + TypeScript + Tailwind 4 + Monaco (npm)
services/api/        FastAPI API (tasks, workspaces, runs, submissions)
services/runner/     Execution service; Linux-only sandbox (runs in Docker)
tasks/<task-id>/     task.json, starter/, hidden_tests/, solution/, EVALUATOR_NOTES.md
scripts/             validate_tasks.py and other dev scripts
docs/                PRD, TRD, architecture, ADRs, security, deployment
```

| Purpose | Command (from repo root unless noted) |
|---|---|
| Python env | `.venv` (Python 3.11): `.venv/Scripts/python -m pip install -r requirements-dev.txt` |
| Full stack | `docker compose up --build` (web :3000, API :8000; runner and db are internal) |
| API tests | `.venv/Scripts/python -m pytest services/api/tests` |
| Runner tests | `docker compose run --rm runner-tests` (needs Linux; never run the sandbox natively on Windows) |
| Task check | `.venv/Scripts/python scripts/validate_tasks.py` |
| Web dev | `cd apps/web && npm run dev` · `npm run lint` · `npm run typecheck` · `npm test` |
| Lint Python | `.venv/Scripts/ruff check services scripts` |

Files must use LF line endings (`.gitattributes`); CRLF breaks scripts inside Linux containers.

## 3. Engineering workflow

Before coding:
1. Inspect the existing repository and current git status.
2. Read the relevant docs and identify the smallest end-to-end slice.
3. State assumptions when requirements are ambiguous.
4. Avoid replacing working architecture without a concrete reason.

While coding:
- Keep modules small and responsibilities clear.
- Use TypeScript types for frontend/API contracts.
- Use Pydantic schemas for API validation.
- Keep task commands in trusted server-side manifests.
- Validate every file path and enforce workspace size limits.
- Add tests with each meaningful feature.
- Keep secrets in environment variables; update `.env.example` with placeholders only.
- Prefer deterministic behavior and explicit error states.
- Do not add unnecessary dependencies.

Before finishing:
- Run relevant tests, lint, and typecheck.
- Report commands run and whether they passed.
- List changed files and known limitations.
- Do not claim a feature works unless it was exercised.
- Do not claim deployment is live unless the URL was verified.

## 4. Frontend conventions

- Next.js + TypeScript.
- Tailwind CSS for styling.
- Monaco Editor for code editing.
- Keep the editor visually primary.
- Keep task instructions available without obscuring the editor.
- Maintain dirty/saved state per file.
- Do not discard edits when changing tabs.
- Use accessible labels, focus states, and keyboard interactions.
- Treat all execution output as plain text.

## 5. Backend conventions

- FastAPI routes should remain thin.
- Put business logic in services and persistence in repositories.
- Validate input and output with Pydantic.
- Use stable error codes.
- Enforce session ownership for workspaces, runs, and submissions.
- Use optimistic concurrency (`expected_revision`) for workspace saves.
- Bound all request and response sizes.

## 6. Runner conventions

- Runner is a separate service and trust boundary.
- Client sends only task ID, run mode, and workspace revision/reference.
- Server resolves the allowed command from trusted task configuration.
- Use non-root execution and strict resource/time/output limits.
- Use fresh per-run workspaces and clean up after execution.
- No network, host mounts, secrets, or Docker socket in candidate execution.
- Test timeout handling and child-process cleanup.

## 7. Git discipline

- Do not commit or push automatically.
- Keep changes scoped and reviewable.
- Use descriptive branch/commit suggestions if asked, but leave commit/push actions to the repository owner.

## 8. Definition of done

A feature is done only when:
- Its behavior matches the documented requirement.
- Error and loading states exist.
- Relevant tests are added and pass.
- No security invariant is violated.
- The README/docs are updated where behavior or setup changed.
