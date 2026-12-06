# Add Filtering to the Task Manager

## Context

The team task board is a small Python package. Tasks are stored by an
in-memory repository and accessed through `TaskService`, which the CLI
(`main.py`) and an upcoming HTTP API both use. People want to find tasks
quickly: "everything that is in progress", "anything mentioning login",
"open tasks about the API".

The `TaskService.list_tasks()` method exists, and its docstring describes the
contract, but the method is not implemented yet. It currently raises
`NotImplementedError`.

## Your task

Implement `TaskService.list_tasks(status=None, query=None)` in
`task_manager/service.py`. Keep the implementation simple and predictable.

## Requirements

- **Signature and return type:** keep `list_tasks(self, status=None, query=None) -> list[Task]`.
- **Status filter:** `status` is a `TaskStatus` or its string value
  (`"todo"`, `"in_progress"`, `"done"`), matched **case-insensitively**
  (`"DONE"` and `"In_Progress"` are valid). `None` means "any status".
- **Invalid status:** any other value, such as `"archived"`, raises
  `ValueError` with a helpful message. It is never silently ignored.
- **Text query:** `query` matches tasks whose **title or description**
  contains the text, ignoring case. Surrounding whitespace is ignored, and
  `None`, `""` or a whitespace-only query means "no text filter". Some tasks
  have no description (`None`); they can still match on their title.
- **Combined filters:** if both `status` and `query` are given, a task must
  match **both**.
- **No mutation:** do not modify the repository's list or any `Task` in it.
  `InMemoryTaskRepository.all()` returns its live internal list.
- **Result:** always return a **new** `list` (callers may change it) holding
  the matching `Task` objects in repository (insertion) order. Return an
  **empty list** when nothing matches.
- **Data shape:** return `Task` instances, the same type and fields callers
  get today. Do not return dicts, tuples or a new class.

## Files

| Path | What it does |
|---|---|
| `task_manager/service.py` | `TaskService`: **implement `list_tasks` here** |
| `task_manager/models.py` | `Task` dataclass and `TaskStatus` enum |
| `task_manager/repository.py` | `InMemoryTaskRepository` and the demo `seed_tasks()` |
| `main.py` | CLI demo that prints the board and several example filters |
| `tests/test_list_tasks.py` | Public tests (read-only) |

## How to run

- **Run** executes `python main.py`: it prints the board, then the result
  (or error) of several example `list_tasks(...)` calls.
- **Test** executes `python -m pytest` on the public tests in `tests/`.
- In a terminal: `python main.py`, `python main.py --status done --query ci`,
  `python -m pytest`.

`tests/` and `pytest.ini` are read-only. You can add helper functions or
modules if you like, but keep the public API unchanged.

## Acceptance criteria

- The function signature and return type are respected.
- Status-only, query-only and combined filters work, with mixed-case input.
- Empty queries and no-match cases behave as described.
- The original task collection and tasks are not mutated.
- All public tests pass. Your submission is also checked against additional
  evaluator tests that are not shown here.
