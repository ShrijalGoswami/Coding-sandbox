# SDE Task Specifications

The assignment requires at least three practical tasks, each with its own instructions, starter files, and completion criteria. The tasks below are proposed MVP content. Public prompts must not reveal private evaluator tests or complete solutions.

## As built (6 Dec 2026)

The packages live in `tasks/<id>/` (`task.json`, `starter/`, `hidden_tests/`, `solution/`, `EVALUATOR_NOTES.md`).
Evaluator notes list each planted defect, its fix and the tests that catch it. `scripts/validate_tasks.py`
checks every package: the starter fails, the reference solution passes public and hidden tests, and the run
script works. Public/hidden tests: debugging 11/25, feature 9/25, API 9/21.

## Task 1: Debugging Existing Code

**ID:** `debugging-basics`  
**Type:** Debugging  
**Language:** Python  
**Level:** Intermediate

### Candidate prompt
You are given a small utility module that calculates order totals and applies discount rules. Some existing behavior is incorrect. Inspect the code, identify the defects, and make the smallest reasonable fixes without breaking valid behavior.

### Candidate-visible requirements
- Correctly calculate line totals and order totals.
- Apply discount rules only when their conditions are met.
- Handle empty input and invalid quantities safely.
- Preserve the documented function signatures.
- Add or update tests where useful.

### Starter files (suggested)
```text
src/
  pricing.py
tests/
  test_pricing.py
README_TASK.md
```

### Completion criteria
- Existing valid scenarios still work.
- Defective scenarios are corrected.
- Edge cases are handled.
- All public tests pass.

### Evaluator-only test themes
- Empty order.
- Quantity zero/negative.
- Discount boundary.
- Decimal rounding.
- Multiple line items.
- Invalid input type.

Do not include evaluator-only cases in the public task response.

## Task 2: Implement a Feature

**ID:** `feature-task-manager`  
**Type:** Feature implementation  
**Language:** Python  
**Level:** Intermediate

### Candidate prompt
A basic task-management module is partially implemented. Add a filtering feature so callers can retrieve tasks by status and optional text query. Keep the implementation simple and predictable.

### Candidate-visible requirements
- Implement `list_tasks(status=None, query=None)`.
- Status filtering must be case-insensitive.
- Query searches task title and description without case sensitivity.
- If both filters are provided, both must apply.
- Do not mutate the original task collection.
- Return an empty list when nothing matches.
- Preserve the existing public data shape.

### Starter files (suggested)
```text
src/
  task_manager.py
tests/
  test_task_manager.py
README_TASK.md
```

### Completion criteria
- Function signature and return type are respected.
- Combined filters work.
- Original data is not mutated.
- Public tests pass.

### Evaluator-only test themes
- No filters.
- Status only.
- Query only.
- Both filters.
- Mixed-case values.
- Empty query and no-match cases.
- Input collection remains unchanged.

## Task 3: API Development

**ID:** `api-development`  
**Type:** Backend API  
**Language:** Python / FastAPI  
**Level:** Intermediate

### Candidate prompt
You are given a small FastAPI service for managing notes. Complete the missing API behavior. Implement validation, consistent error handling, and persistence using the provided SQLite repository abstraction.

### Candidate-visible requirements
- `GET /notes`: list notes.
- `GET /notes/{note_id}`: retrieve one note; return 404 if absent.
- `POST /notes`: create a note; validate title and body.
- `PATCH /notes/{note_id}`: update supplied fields; return 404 if absent.
- `DELETE /notes/{note_id}`: delete a note; return 204 if successful.
- Use the repository abstraction rather than bypassing it.
- Return consistent response schemas.

### Starter files (suggested)
```text
app/
  main.py
  models.py
  schemas.py
  repository.py
tests/
  test_notes_api.py
README_TASK.md
```

### Completion criteria
- All required endpoints behave as described.
- Invalid payloads receive appropriate 4xx responses.
- Missing resources return 404.
- Database interactions use the repository.
- Tests pass.

### Evaluator-only test themes
- Valid CRUD lifecycle.
- Empty/whitespace title.
- Missing note ID.
- Partial update.
- Persistence across repository instances if supported.
- Malformed payload.
- Delete idempotency policy (choose and document one behavior).

## Task packaging contract

Each task directory should include:
- `task.json` manifest (public metadata, allowed run/test modes, server-side command IDs).
- Starter source files.
- Public tests or public examples.
- Candidate-facing `README_TASK.md`.
- Evaluator-only tests stored separately from public assets.

Never ship evaluator-only tests in the public starter workspace if the platform is intended to provide hidden evaluation.
