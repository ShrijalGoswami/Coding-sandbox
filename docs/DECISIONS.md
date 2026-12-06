# Architecture Decision Records (ADRs)

## ADR-001: Separate candidate execution from FastAPI

**Status:** Accepted

**Context:** The assignment explicitly prohibits running candidate code in the FastAPI application process and prohibits exposing the host Docker socket.

**Decision:** FastAPI validates and orchestrates jobs. A separate private runner service executes candidate code inside a restricted environment.

**Consequences:** More infrastructure and integration work, but a safer trust boundary and clearer responsibility separation.

## ADR-002: Python-first execution for the MVP

**Status:** Accepted (6 Dec 2026)

**Context:** Deadline is short, while the assignment requires three task types but does not mandate multiple execution languages.

**Decision:** Implement the three starter tasks in Python first. The editor can still provide syntax highlighting for common file types, but only explicitly supported task commands are executable.

**Consequences:** Smaller runner surface and faster validation. Multi-language execution remains future work.

## ADR-003: Server-side task command allowlist

**Status:** Accepted

**Context:** Accepting arbitrary commands from the browser would make the runner an exposed command execution service.

**Decision:** Each task manifest defines permitted run/test command identifiers. The server resolves these identifiers to fixed command argument arrays.

**Consequences:** Task authors must update trusted manifests when adding execution modes. Safer than client-controlled shell strings.

## ADR-004: Revisioned workspace saves

**Status:** Accepted

**Context:** Autosave and multiple tabs can cause stale writes and lost edits.

**Decision:** Workspace writes include `expected_revision`. The API rejects stale writes with HTTP 409.

**Consequences:** Frontend must handle conflicts and avoid marking newer local buffers as saved based on older responses.

## ADR-005: PostgreSQL for durable metadata

**Status:** Accepted (6 Dec 2026) — Render free Postgres in production, Postgres container locally, SQLite for unit tests

**Context:** The assignment requires persistent candidate work but does not prescribe a database.

**Decision:** Use PostgreSQL for sessions, task metadata, workspaces, runs, and submissions. Store small workspace snapshots as JSONB initially, with strict size limits.

**Consequences:** Adds database setup and migrations, but provides durable persistence and transactional revisions.

## ADR-006: Explicit run/test controls instead of a general shell

**Status:** Accepted (6 Dec 2026), refined by ADR-011

**Context:** The assignment asks for a terminal panel and execution, but a general-purpose shell significantly increases security and implementation scope.

**Decision:** Deliver a terminal-style output panel with server-defined Run and Run Tests actions for the MVP.

**Consequences:** Less shell fidelity, but a safer and more reliable assessment workflow. Document this scope honestly.

## ADR-007: Free-tier deployment topology (runner reachable only with signed requests)

**Status:** Accepted (6 Dec 2026)

**Context:** The owner decided to use free resources only. Render private services have no free instance type; free web services cannot receive private-network traffic. The original rule "never expose the runner publicly" cannot be met for free on Render.

**Decision:** Vercel (Hobby) hosts the web app. Render free web services host the API and the runner as two separate Docker services. Render free Postgres stores data. The runner has a public URL but every job request must carry an HMAC-SHA256 signature over `timestamp + method + path + sha256(body)` with a shared secret held only by the API and runner; requests older than 60 s or with a bad signature get 401. `/health` is the only unauthenticated route and returns no secrets. In Docker Compose the runner stays on an internal network with no published port, so the original rule holds locally.

**Consequences:** Documented deviation from AGENTS.md §2. Upgrading to a paid private service later is a config change (`RUNNER_URL`), no code change. Free services sleep after 15 min idle (~1 min wake-up) and run on 0.1 CPU, so timeouts are configurable per environment and the UI shows a wake-up state.

## ADR-008: Per-job sandbox inside the runner container

**Status:** Accepted (6 Dec 2026)

**Context:** We cannot use the Docker socket, Docker-in-Docker (needs privileged mode), or kernel network namespaces on Render. Container isolation alone does not stop concurrent jobs from reading each other's files or the runner's `/proc/<pid>/environ` when they share a UID.

**Decision:** The runner supervisor runs each job through a small launcher that, before `exec`: sets rlimits (CPU, address space, file size, process count, open files, no core dumps), drops to a dedicated unprivileged UID per concurrency slot, sets `PR_SET_NO_NEW_PRIVS`, and installs a seccomp-BPF filter that denies non-`AF_UNIX` sockets (no network), namespace creation, `ptrace`, `mount`, `bpf`, `io_uring`, kernel keyring and module syscalls. Each job gets a fresh 0700 directory, a scrubbed environment, a wall-clock timeout, output caps, and a kill sweep of every process owned by the slot UID. Docker Compose adds read-only root FS, dropped capabilities, `no-new-privileges`, PID/memory/CPU limits and an internal network.

**Consequences:** Works on any Linux Docker host, including Render, without privileges. It is still a shared-kernel design; the production path is gVisor or Firecracker microVMs (documented in README).

## ADR-009: Synchronous, time-bounded runs

**Status:** Accepted (6 Dec 2026)

**Decision:** `POST /runs` calls the runner synchronously and returns the finished run (bounded by the run timeout), while still recording a run ID and status so `GET /runs/{id}` works. No job queue.

**Consequences:** Simple and reliable for one-instance deployments. A queue + polling is the scale-out path.

## ADR-010: Hidden tests run at submission with canonical test files

**Status:** Accepted (6 Dec 2026)

**Decision:** Submitting stores an immutable snapshot first, then grades it: the API overlays the task's canonical public tests and `pytest.ini`, removes candidate-supplied pytest config (`conftest.py`, `pytest.ini`, `pyproject.toml`, `setup.cfg`, `tox.ini`), adds `hidden_tests/`, and runs mode `grade`. Hidden test results are stored for evaluators and never returned to the candidate. Resubmission is allowed; each submission is immutable and the latest counts.

**Consequences:** Candidates cannot trivially fake results by editing tests or adding pytest hooks. A determined candidate could still tamper from inside imported code; submissions keep the full snapshot for human review.

## ADR-011: Terminal with mapped commands, not a shell

**Status:** Accepted (6 Dec 2026)

**Decision:** The terminal (xterm.js) accepts a few familiar commands (`help`, `clear`, `ls`, `cat`, `run`, `python main.py`, `test`, `pytest [file]`, `submit`). The browser maps them to an allowed run mode (plus an optional test-file target validated server-side) and never sends command text to the server.

**Consequences:** Feels like a terminal, keeps the "no arbitrary shell" rule.

## ADR-012: Base64 transport encoding for file contents

**Status:** Accepted (6 Dec 2026, owner decision)

**Context:** Render routes all traffic through a Cloudflare WAF that customers cannot configure. On the live deployment it returned 403 for workspace saves (e.g. a task brief) and for every API-to-runner job, because the request bodies contain source code. Locally everything worked.

**Decision:** The web app sends file contents as `content_b64` (base64 of UTF-8), and the API base64-wraps the signed job body it sends to the runner (`{"b64": ...}`). The API and runner still accept plain JSON (`content`) for tests and local tools.

**Consequences:** About 33% larger payloads, well inside the size limits. Render's WAF no longer inspects code inside these requests. That WAF protects generic web apps from injection payloads; this product transports untrusted code by design and handles it with its own controls (path/size validation, signed jobs, the per-job sandbox). The owner can ask Render support to tune the WAF instead (blocked Ray ID `a65a0f22cb9b7a80-BOM`) and drop the wrapping later.
