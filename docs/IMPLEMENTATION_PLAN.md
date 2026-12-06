# Implementation Plan
## Deadline-driven delivery plan

**Current planning date:** Sunday, 6 December 2026  
**Deadline:** Tuesday, 8 December 2026, 10:00 AM IST

## Revised plan (6 Dec 2026, owner decision): finish today, free resources only

| # | Time (IST, Sun 6 Dec) | Step | Exit gate |
|---|---|---|---|
| 1 | 12:00–12:45 | Repo foundations, docs updated with decisions (ADR-007…011) | repo + docs in place |
| 2 | 12:45–14:30 | Runner service + per-job sandbox + hostile-code tests | attack suite contained in Docker |
| 3 | 12:45–15:00 (parallel) | Three task packages + `scripts/validate_tasks.py` | starter fails, solution passes |
| 4 | 14:30–16:30 | API: DB, sessions, tasks, workspace, runs, submissions | API tests green |
| 5 | 16:30–20:30 | IDE frontend: layout, explorer, Monaco tabs, terminal, tests, submit | 3 tasks solvable locally end to end |
| 6 | 20:30–22:00 | Deploy: Render (API, runner, Postgres) + Vercel (web); attack suite on Render | live URL verified |
| 7 | 22:00–23:30 | QA, README, limitations, screenshots | README matches reality |

Free-tier constraints: no private services (ADR-007), 0.1 CPU and ~1 min wake-up for free web services, free Postgres expires after 30 days.

The schedule is aggressive. Prioritize a complete end-to-end slice before polishing secondary IDE features.

## Delivery strategy

Build vertically:
1. A candidate can load a task.
2. Candidate can edit starter files.
3. Candidate can save.
4. Candidate can run a predefined command in an isolated worker.
5. Candidate can see results.
6. Candidate can submit.

Then add the remaining tasks and IDE conveniences.

## Phase 0: Repository and foundations
- Create monorepo structure.
- Initialize Next.js TypeScript app and FastAPI service.
- Add environment configuration and health endpoints.
- Add Docker Compose for web, API, database, and private runner.
- Add formatting, linting, typechecking, and basic CI scripts.

**Exit gate:** clean checkout starts locally; API health check passes.

## Phase 1: Backend contracts and task catalog
- Define task manifests and starter-file loading.
- Implement task list/detail endpoints.
- Implement anonymous assessment session for prototype.
- Implement workspace initialization, validation, revisioned save, and load.
- Add database migrations or a clearly documented local persistence strategy.

**Exit gate:** API integration tests cover task load and workspace save/restore.

## Phase 2: IDE workspace
- Build dark app shell.
- Build task instructions panel and file explorer.
- Integrate Monaco Editor.
- Implement tabs and dirty-state tracking.
- Implement create/rename/delete file operations.
- Add basic search and keyboard shortcuts.
- Add bottom panel with Output and Tests tabs.

**Exit gate:** candidate can edit all task files and retain changes while switching tabs.

## Phase 3: Execution and testing
- Define server-side allowed commands per task.
- Implement runner internal job contract.
- Implement isolated execution with resource/time/output limits.
- Implement run and test modes.
- Persist run metadata and bounded output.
- Display running/completed/failed/timed-out states.

**Exit gate:** a passing task run, a failing task run, and a timeout scenario are demonstrated; API stays responsive.

## Phase 4: Three tasks and submission
- Implement debugging task starter project.
- Implement feature task starter project.
- Implement FastAPI CRUD task starter project.
- Add public tests and private evaluator tests separation.
- Implement immutable submission snapshots and confirmation UI.

**Exit gate:** all three task workspaces load, run, test, save, and submit.

## Phase 5: Stabilization and delivery
- Run frontend and backend test suites.
- Test path traversal, oversized payload, timeout, output flood, and runner outage.
- Verify Docker Compose from clean state.
- Configure CORS and production environment variables.
- Deploy frontend and API; confirm runner isolation on target infrastructure.
- Update README with exact commands, live URLs, known limitations, and screenshots if useful.
- Record a short demo walkthrough.

**Exit gate:** all MVP acceptance criteria in PRD are met or explicitly documented as limitations.

## Suggested time allocation

| Workstream | Priority | Estimate |
|---|---|---:|
| Project skeleton + contracts | P0 | 2-3 hours |
| Workspace API + persistence | P0 | 3-4 hours |
| IDE shell + Monaco + file tree | P0 | 5-7 hours |
| Runner + run/test workflow | P0 | 5-7 hours |
| Three task packages | P0 | 3-4 hours |
| Submission workflow | P0 | 1-2 hours |
| Docker/deploy/stabilization | P0 | 3-4 hours |
| UI polish and extras | P1 | Remaining time |

Estimates are planning assumptions, not guarantees. Keep a working vertical slice early.

## Critical path

```mermaid
flowchart TD
    A[Repo + contracts] --> B[Task/workspace API]
    B --> C[Monaco workspace]
    B --> D[Runner contract]
    D --> E[Isolated run/test]
    C --> F[Save + submit UI]
    E --> G[Output/test UI]
    F --> H[End-to-end QA]
    G --> H
    H --> I[Deployment + README]
```

## Scope cuts if behind schedule

Cut in this order:
1. Advanced workspace-wide search; retain current-file search.
2. Drag-and-drop file operations.
3. Resizable panels; use fixed sensible layout.
4. Autosave sophistication; retain explicit save and safe debounced save.
5. Interactive shell; use Run and Run Tests controls with terminal-style output.
6. Multiple languages; retain Python-only runner.

Do not cut:
- Three distinct tasks.
- Actual editable files and Monaco integration.
- Save/restore.
- Working run/test feedback.
- Submission snapshot.
- Execution isolation and security controls.
- Docker compatibility and deployment documentation.

## Daily checkpoints

### 6 December
- Freeze architecture and API contracts.
- Establish repository and services.
- Build task/workspace API.
- Start frontend workspace and Monaco integration.

### 7 December
- Complete save/load and file operations.
- Complete runner integration and run/test UI.
- Add all three tasks and submission.
- Start end-to-end QA and deployment.

### 8 December (before 10:00 AM IST)
- Final smoke tests.
- Confirm live deployment and Docker instructions.
- Verify README and known limitations.
- Reserve time for deployment rollback/fixes.
