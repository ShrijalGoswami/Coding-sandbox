# SDE Sandbox: Interactive Coding Assessment

A browser-based, VS Code-style workspace where candidates solve real engineering tasks: debug existing code,
implement a feature, and build API endpoints. They edit files in Monaco, run their program and the test suite in
an **isolated execution service**, see structured results, and submit an immutable snapshot for review.

| | |
|---|---|
| **Live app** | https://coding-sandbox.vercel.app (free tier: the first request after idle can take ~1 minute while the servers wake up) |
| **API docs** | https://sde-sandbox-api.onrender.com/docs |
| **Stack** | Next.js 16 · TypeScript · Tailwind 4 · Monaco · xterm.js · FastAPI · SQLAlchemy · PostgreSQL · Docker |
| **Deploy** | Vercel (web) + Render free tier (API, runner, Postgres) |

## What a candidate gets

- **IDE layout**: activity bar, file explorer, tabs, Monaco editor, Terminal / Output / Tests panel, status bar, resizable panels, dark theme.
- **Files**: create, rename, delete files and folders (inline editing, context menu, F2 / Del), quick open (Ctrl+P), workspace search (Ctrl+Shift+F), in-file find/replace (Ctrl+F / Ctrl+H).
- **Three tasks**, each with its own brief, starter repo, completion criteria and tests (see below).
- **Run & test**: Run (Ctrl+Enter) and Test (Ctrl+Shift+Enter) buttons, or a terminal that understands `run`, `python main.py`, `pytest [file]`, `ls`, `cat`, `submit`. Results show stdout/stderr, exit code, duration, timeouts, limits hit, and per-test pass/fail with failure details.
- **Never lose work**: autosave (1.2 s debounce) + Ctrl+S, revisioned saves with conflict detection across tabs, a local draft backup that survives refreshes and outages, and run history restored on reload.
- **Submit**: saves, snapshots the workspace immutably, grades it with the original tests plus hidden tests, and shows a confirmation. Resubmission is allowed; the latest counts.

## What an evaluator gets

The evaluator dashboard at [`/admin`](https://coding-sandbox.vercel.app/admin) asks for the evaluator token (`ADMIN_TOKEN` on the API service) and then shows:

- every candidate and submission, with public and hidden scores, searchable by name or session ID and filterable by task (latest submission per candidate by default, since the latest counts);
- for each submission, the public and hidden test results case by case with failure details, every submitted file, the grading output, and the candidate's earlier attempts.

The token stays in that browser tab (`sessionStorage`) and is sent only to the API in the `X-Admin-Token` header. Without it, the evaluator endpoints return 403; if `ADMIN_TOKEN` is unset, they return 404.

## Architecture

```text
 Browser (Vercel)                      Render (free)                           Render (free)
┌──────────────────────┐  HTTPS/JSON  ┌──────────────────────────────┐ signed ┌────────────────────────────────┐
│ Next.js + Monaco     │ ───────────► │ FastAPI API                  │ ─────► │ Runner service (separate image)│
│ xterm.js terminal    │ X-Session-Id │ • tasks, workspaces, runs,   │  HMAC  │ • resolves command from task   │
│ zustand store        │              │   submissions                │        │   manifest (never from request)│
│ autosave + drafts    │              │ • path/size validation       │        │ • per-job sandbox (see below)  │
└──────────────────────┘              │ • never executes user code   │        └────────────────────────────────┘
                                      └──────────────┬───────────────┘
                                                     │ SQLAlchemy + Alembic
                                               ┌─────▼──────┐
                                               │ PostgreSQL │ sessions · workspaces (JSONB + revision)
                                               └────────────┘ runs · immutable submissions
```

- **Web** (`apps/web`) holds editor state in a zustand store. Saves send the whole snapshot with `expected_revision`; a stale revision returns `409` and the UI offers "load saved" or "keep mine".
- **API** (`services/api`) has thin routes, logic in services, Pydantic contracts and a stable error envelope `{"error": {code, message, request_id}}`. It builds jobs from trusted task manifests, sends them to the runner over HTTP, parses JUnit XML with `defusedxml`, and stores bounded output.
- **Runner** (`services/runner`) is the only component that executes candidate code. It is a separate container with its own image, which contains task manifests only (no solutions or hidden tests).
- **Tasks** (`tasks/<id>/`) contain `task.json` (metadata, run/test commands), `starter/`, `hidden_tests/`, `solution/` (CI only), and `EVALUATOR_NOTES.md`.

## Execution isolation

The assignment forbids running candidate code in the FastAPI process or exposing the Docker socket. Neither
happens here. Free PaaS hosts don't allow privileged containers or Docker-in-Docker, so isolation is built from
standard Linux primitives that work on any Docker host:

| Layer | Control |
|---|---|
| Separate service | Candidate code only runs in the runner container. The API only sends HTTP requests, signed with HMAC-SHA256 (timestamp + method + path + body hash, 60 s window). The runner has no DB credentials and no Docker socket. |
| Trusted commands | The browser sends a task ID, a mode (`run`/`test`) and optionally a test file that must match `tests/test_*.py`. The runner looks up the actual argv in its own copy of `task.json`. There is no shell and no client-supplied command, flags, env or limits. |
| Per-job identity | Each concurrency slot has its own unprivileged UID (20000+). Jobs never run as root, can't read other jobs' files, and can't read the runner's `/proc/<pid>/environ` (where its secret lives). |
| seccomp-BPF | Installed by `runner/jail.py` before `exec`, with `no_new_privs`. Allows only `AF_UNIX` sockets (no network), and blocks namespaces (`unshare`, `setns`, `clone` NS flags), `ptrace`, `mount`, `bpf`, `io_uring`, keyrings and kernel modules. |
| rlimits | CPU time, address space (768 MB), file size (16 MB), 64 processes, 256 open files, no core dumps. |
| Wall clock | 10 s run / 20 s test locally (configurable; 30/60 s on Render's 0.1 CPU). On timeout **every process owned by the slot UID** is killed, which also catches double-forked daemons. `tini` reaps zombies. |
| Cleanup as the slot user | `runner/reaper.py` drops to the slot UID to `kill(-1)`, read the report, wipe the job dir and delete anything the UID left in `/tmp`/`/dev/shm`. So the supervisor needs only `SETUID`, `SETGID`, `CHOWN` (no `KILL`/`DAC_OVERRIDE`/`FOWNER`), which is exactly what Render grants. |
| Filesystem | Fresh `0700` job directory per run, deleted afterwards. Scrubbed environment. Output files live in a root-owned directory, so the candidate can't redirect result collection with symlinks. stdout/stderr capped at 64 KB. |
| Container (Compose) | Read-only root FS, size-capped `tmpfs`, `cap_drop: ALL` plus `SETUID`/`SETGID`/`CHOWN`, `no-new-privileges`, PID/memory/CPU limits, **internal network with no internet**, no published port. |
| Grading integrity | Submissions overlay the original `tests/` and `pytest.ini`, strip candidate `conftest.py`/`pyproject.toml`/…, and add hidden tests. Hidden results are only visible to evaluators. |

**Verified, not just configured.** `services/runner/tests/test_sandbox_security.py` (32 tests, run under the
Compose hardening with Render's capability set) submits hostile programs and checks each is contained:
- infinite loops and sleeps;
- fork bombs and orphaned background processes;
- memory bombs, 64 MB file writes and output floods;
- TCP/UDP sockets, reads of `/proc/*/environ`, `unshare`/`ptrace`/`mount`;
- reading another concurrent job's files;
- files left in `/tmp` for the next job on the same slot, directories chmod-ed to 000 to resist cleanup;
- path traversal.

The runner also self-tests these controls at startup and reports them on `/health`; it refuses jobs if they don't hold.

**Limitations (honest version).** This is a shared-kernel sandbox. For hostile-at-scale production use I would
run each job in gVisor or a Firecracker microVM. On Render's free tier, private services aren't available, so the
runner has a public URL protected by request signing (documented in
[ADR-007](docs/DECISIONS.md)). Network blocking there relies on seccomp, because Render's network can't be changed.

## The three tasks

| # | Task | Type | What the candidate does | Public / hidden tests |
|---|---|---|---|---|
| 1 | Fix the Order Pricing Module | Debugging | Find 5 planted bugs (threshold boundary, float vs `Decimal` rounding, mutable default, empty-order crash, quantity validation) | 11 / 25 |
| 2 | Add Filtering to the Task Manager | Feature | Implement `list_tasks(status, query)` per the acceptance criteria in a partially built app | 9 / 25 |
| 3 | Complete the Notes REST API | API | Implement get/create/update/delete endpoints with validation, 404 error envelope, SQLite repository | 9 / 21 |

The starters fail their public tests. Reference solutions pass public and hidden tests; `scripts/validate_tasks.py`
proves this for every task.

## Run it locally

Prerequisites: Docker Desktop (or Docker Engine + Compose v2).

```bash
cp .env.example .env              # then set RUNNER_SHARED_SECRET (and optionally ADMIN_TOKEN)
docker compose up --build         # web :3000, API :8000 (runner + Postgres stay internal)
```

Open http://localhost:3000. API docs: http://localhost:8000/docs.

Developing without rebuilding images (Python 3.11 + Node 24):

```bash
python -m venv .venv && .venv/Scripts/python -m pip install -r requirements-dev.txt   # bin/ on macOS/Linux
cd apps/web && npm ci && npm run dev                                                   # web against API :8000
```

## Tests

| Suite | Command | Result |
|---|---|---|
| Runner hostile-code suite (hardened container) | `docker compose --profile test run --rm runner-tests` | 32 passed |
| API unit/integration (fake runner, SQLite) + migrations | `.venv/Scripts/python -m pytest services/api/tests` | 28 passed |
| Task packages (starter fails, solution passes) | `.venv/Scripts/python scripts/validate_tasks.py` | 21/21 checks |
| End-to-end against a running stack | `.venv/Scripts/python scripts/e2e_smoke.py --api http://localhost:8000 --admin-token …` | all passed locally and against production (Render) |
| Web unit tests, lint, types, build | `cd apps/web && npm test && npm run lint && npm run typecheck && npm run build` | passing |
| Python lint | `.venv/Scripts/ruff check services scripts` | clean |

## Deployment

**Render** (Blueprint in [`render.yaml`](render.yaml)) creates `sde-sandbox-runner` and `sde-sandbox-api` (Docker,
free) and `sde-sandbox-db` (Postgres, free). The shared secret is generated once and copied to the API. After the
first deploy, set two values on the API service: `RUNNER_URL` (the runner's public URL) and `CORS_ORIGINS` (the
Vercel URL). Migrations run automatically on API start (`alembic upgrade head`). Vercel deploys every push to
`main`; the Render services are deployed manually (Manual Deploy → Deploy latest commit).

**Vercel** imports the repo with root directory `apps/web` and sets
`NEXT_PUBLIC_API_BASE_URL=https://<api>.onrender.com`.

Free-tier behaviour: services sleep after 15 minutes idle and take about a minute to wake. The landing page polls
`/ready` and shows "Waking up sandbox servers…" until both the API and the runner respond. An uptime monitor on
the API's `/health` (it answers `GET` and `HEAD`) keeps the API awake; mind Render's shared 750 free instance hours
a month. Step-by-step notes, the keep-alive budget and a log of the production issues found and fixed are in
[docs/DEPLOYMENT.md](docs/DEPLOYMENT.md).

## Repository layout

```text
apps/web/            Next.js app (src/app, src/components/ide, src/components/admin, src/store, src/lib)
services/api/        FastAPI app, Alembic migrations, tests
services/runner/     Runner service (runner/jail.py = per-job launcher), hostile-code tests
tasks/               Three task packages + requirements available to candidate code
scripts/             validate_tasks.py, e2e_smoke.py
docs/                PRD, TRD, architecture, API spec, security, data model, ADRs, plans
docker-compose.yml   Local stack with hardened runner      render.yaml   Render Blueprint
```

## Known limitations

- Anonymous sessions: the session ID is a bearer secret kept in `localStorage`. Production would use SSO or signed invite links.
- One shared evaluator token, with no per-reviewer accounts or audit trail. Production would put evaluators behind SSO with roles.
- Python-only execution (ADR-002). The runner's manifest/argv model makes adding runtimes a manifest change plus an image change.
- The terminal maps a fixed set of commands rather than providing an interactive shell, and programs get no stdin (ADR-011).
- Runs are synchronous and time-bounded (ADR-009). Scaling out would add a queue and polling.
- Rate limiting is in-memory (one API instance).
- File contents travel base64-encoded (browser → API, API → runner), because Render's non-configurable edge firewall blocks request bodies containing source code ([ADR-012](docs/DECISIONS.md)).
- Free-tier hosting: Render's free Postgres expires 30 days after creation (around 5 Jan 2027) and has no backups; the free web services sleep when idle and share 750 instance hours a month.

## Documentation

[PRD](docs/PRD.md) · [TRD](docs/TRD.md) · [Architecture](docs/ARCHITECTURE.md) · [API spec](docs/API_SPEC.md) ·
[Execution security](docs/EXECUTION_SECURITY.md) · [Tasks](docs/TASKS_SPEC.md) · [Data model](docs/DATA_MODEL.md) ·
[Decisions (ADRs)](docs/DECISIONS.md) · [Test plan](docs/TEST_PLAN.md) · [Deployment](docs/DEPLOYMENT.md) ·
[Implementation plan](docs/IMPLEMENTATION_PLAN.md) · [Agent instructions](AGENTS.md)
