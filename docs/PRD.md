# Product Requirements Document (PRD)
## SDE Interactive Coding Sandbox

| Field | Value |
|---|---|
| Product | SDE Interactive Coding Sandbox |
| Version | 1.0 |
| Status | Proposed baseline |
| Source | Candidate Assignment: SDE Interactive Coding Sandbox |
| Deadline | 8 December 2026, 10:00 AM IST |

## 1. Product vision

Provide candidates with a realistic browser-based software development workspace in which they can solve practical engineering tasks using familiar IDE workflows. The product should let an evaluator assess how candidates inspect code, debug defects, implement features, develop APIs, run tests, and submit working solutions.

## 2. Problem statement

A conventional assessment form does not reflect day-to-day software engineering. Candidates need a workspace with files, an editor, terminal/output feedback, test execution, and a reliable way to preserve and submit work. The platform must also execute untrusted code safely.

## 3. Goals

1. Provide a clean, dark, VS Code-inspired coding workspace.
2. Support file and folder operations and multiple editor tabs.
3. Ship at least three distinct practical SDE tasks.
4. Allow candidates to run code and predefined tests.
5. Display execution output, errors, and test results clearly.
6. Persist candidate progress and submissions.
7. Isolate candidate code execution from the API process and host.

## 4. Non-goals for the deadline MVP

- Full VS Code feature parity or extension marketplace.
- Real-time collaborative editing.
- AI code completion or AI evaluation.
- Multi-language execution unless the core Python workflow is already reliable.
- Full identity provider, organization management, billing, or proctoring.
- Production-grade autoscaling or a distributed job scheduler.
- Arbitrary internet access from candidate programs.

## 5. Personas

### Candidate
Needs to understand the task quickly, navigate a starter repository, edit code, run tests, diagnose failures, save progress, and submit without losing work.

### Evaluator / assessment owner
Needs three credible tasks, clear acceptance criteria, repeatable tests, and a submission artifact that can be reviewed.

## 6. Primary user journey

1. Candidate lands on the assessment page.
2. Candidate selects one of the three tasks.
3. Task instructions and starter workspace load.
4. Candidate edits files and sees unsaved/saved state.
5. Candidate runs code or task tests.
6. Candidate reviews output and iterates.
7. Candidate submits.
8. Candidate sees a submission confirmation and timestamp.

## 7. Functional requirements

### FR-01: Workspace layout
- Show a task/instructions panel, file explorer, editor, and terminal/output area.
- Keep the editor as the primary visual focus.
- Support a usable responsive layout; on narrow screens, panels may become collapsible or stacked.

### FR-02: File explorer
- Display files and folders in a tree.
- Create, rename, and delete files/folders.
- Open a file in the editor.
- Prevent path traversal and operations outside the task workspace.

### FR-03: Code editor
- Use Monaco Editor or a comparable editor.
- Provide syntax highlighting for supported file types.
- Support multiple tabs.
- Track dirty/unsaved state.
- Support basic find and keyboard shortcuts.
- Preserve edits when switching tabs and panels.

### FR-04: Terminal and output
- Provide a terminal-like output panel.
- The MVP may provide command presets rather than a general interactive shell.
- Show stdout, stderr, exit code, execution duration, and timeout status.
- Do not expose a host shell or arbitrary server commands.

### FR-05: Task catalog and instructions
- Provide at least three tasks.
- Each task has a title, difficulty/label, description, starter files, run/test commands, and completion criteria.
- Task instructions remain accessible while editing.

### FR-06: Code execution
- Candidate can run the task's permitted entry point.
- Candidate can run predefined tests.
- Execution occurs in an isolated worker/container, never in the FastAPI process.
- Enforce time, memory, CPU, output, and filesystem limits.

### FR-07: Progress persistence
- Save file contents and workspace metadata.
- Support explicit save and preferably debounced autosave.
- Restore the most recently saved workspace when the candidate returns to the task.

### FR-08: Submission
- Submit the current workspace snapshot.
- Persist task/candidate identifiers, file snapshot, status, and submission timestamp.
- Prevent silent data loss; warn about unsaved changes before submit.
- Show a clear success/failure response.

### FR-09: Test results
- Show total, passed, failed, and skipped tests when available.
- Show individual test names and concise failure details.
- Distinguish execution failure from assertion/test failure.

## 8. Non-functional requirements

| Area | Requirement |
|---|---|
| Security | Untrusted code isolated from API and host; no host Docker socket exposed to app/runner |
| Reliability | A failed run must not corrupt saved workspace state |
| Performance | Workspace should become interactive promptly; execution must be asynchronous or time-bounded |
| Usability | Clear hierarchy, minimal chrome, keyboard-friendly controls |
| Maintainability | Typed API contracts, modular frontend/backend, documented task definitions |
| Portability | Docker Compose local deployment; deployable frontend and backend separately |
| Observability | Structured logs with run IDs; never log secrets or full candidate source by default |

## 9. MVP acceptance criteria

- [ ] Candidate can open all three tasks.
- [ ] Each task has its own instructions and starter files.
- [ ] Candidate can create, edit, rename, and delete workspace files.
- [ ] Candidate can open multiple tabs and switch between them without losing edits.
- [ ] Search works within the current file or workspace (implementation scope clearly documented).
- [ ] Candidate can save and reload workspace changes.
- [ ] Candidate can run the allowed program.
- [ ] Candidate can run predefined tests.
- [ ] UI displays stdout/stderr and clear pass/fail results.
- [ ] Candidate can submit a saved snapshot.
- [ ] Candidate code does not run in the FastAPI process.
- [ ] No application component exposes the host Docker socket to candidate-controlled code.
- [ ] Docker Compose starts the local stack.
- [ ] README explains architecture, isolation, and deployment.

## 10. Success measures for demo

- All three task flows can be completed from task selection through test run.
- A deliberate failing test is shown as failed; a corrected solution passes.
- Refreshing the browser restores saved edits.
- A submission can be retrieved for review.
- A deliberately non-terminating program is stopped by timeout.
- Runner failure is reported without taking down the API.

## 11. Assumptions and open questions

- The assignment does not define authentication or candidate identity. MVP may use an anonymous assessment session ID, clearly documented as a prototype limitation.
- The assignment does not mandate a database. PostgreSQL is recommended for durable metadata; workspace files can be stored as records or object storage.
- Python is the initial execution language to keep the runner scope bounded. This is a proposed implementation choice, not an explicit assignment requirement.
- A controlled execution service is acceptable under the assignment. Exact deployment restrictions and available infrastructure should be confirmed before production use.
