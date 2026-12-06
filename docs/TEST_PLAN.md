# Test Plan

## 1. Testing objectives

Verify that the product supports the complete candidate workflow and that candidate code cannot trivially escape its execution boundary or destabilize the API.

## 2. Frontend tests

- Task list renders all three tasks.
- Task instructions and acceptance criteria render correctly.
- Selecting a task loads its files.
- Opening a file creates/activates a tab.
- Editing marks a file dirty.
- Switching tabs preserves buffers.
- Create, rename, and delete file operations update the tree safely.
- Save updates revision and saved indicator.
- Refresh restores saved content.
- Run/test controls show loading and disabled states appropriately.
- stdout/stderr render as text.
- Test summary correctly distinguishes passed/failed/skipped.
- Submit warns or saves when dirty and displays confirmation.

## 3. Backend unit/integration tests

- Task list/detail returns only public task metadata.
- Unknown task returns 404.
- Workspace initializes from starter files.
- Workspace save increments revision.
- Stale revision returns 409.
- Absolute paths and traversal paths are rejected.
- Oversized files/workspaces are rejected.
- Session cannot access another session's workspace/run/submission.
- Invalid run mode is rejected.
- Client cannot supply an arbitrary command.
- Submission snapshot is immutable.
- Runner unavailable produces a stable error and does not corrupt workspace.
- Output is truncated at configured limit.

## 4. Runner security tests

Run these only in the isolated test environment:
- Infinite loop is terminated at timeout.
- Child process is terminated when parent times out.
- Memory-intensive program is constrained.
- Excessive process creation is constrained.
- Large stdout/stderr is truncated.
- Network connection attempt fails.
- Candidate cannot read API environment variables.
- Candidate cannot access host paths.
- Candidate cannot access another run's files.
- Symlink/path traversal attempts are rejected.
- Candidate process runs as non-root.
- Runner failure does not crash FastAPI.

## 5. End-to-end acceptance scenarios

### Scenario A: Debugging
1. Open debugging task.
2. Inspect starter code.
3. Run tests and observe failures.
4. Fix defects.
5. Run tests and observe passing results.
6. Save and submit.

### Scenario B: Feature implementation
1. Open feature task.
2. Implement requested filter behavior.
3. Run tests.
4. Verify edge cases.
5. Save and submit.

### Scenario C: API development
1. Open API task.
2. Complete missing CRUD behavior.
3. Run API tests through the controlled task runner.
4. Verify validation and 404 behavior.
5. Save and submit.

### Scenario D: Persistence
1. Edit a file.
2. Save.
3. Refresh browser.
4. Confirm content is restored.

### Scenario E: Timeout
1. Run a deliberately non-terminating program.
2. Confirm timeout status is shown.
3. Confirm API remains responsive.
4. Confirm workspace remains intact.

## 6. Release checklist

- [ ] Frontend lint/typecheck passes.
- [ ] Backend tests pass.
- [ ] Runner security tests pass in target environment.
- [ ] Three task flows pass end-to-end.
- [ ] Save/restore works.
- [ ] Submission snapshot works.
- [ ] Docker Compose clean build works.
- [ ] CORS and environment variables are correct.
- [ ] Runner is private and isolated.
- [ ] README and deployment instructions are accurate.
