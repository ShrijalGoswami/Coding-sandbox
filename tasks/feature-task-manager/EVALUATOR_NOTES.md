# Evaluator notes: feature-task-manager

Reviewer-only. Do not share with candidates.

## Missing piece

`TaskService.list_tasks(status=None, query=None)` in `task_manager/service.py`
raises `NotImplementedError`. Everything else (model, repository, seed data,
CLI) works. The reference implementation is `solution/task_manager/service.py`:
a list comprehension over `repository.all()`, plus `_parse_status()` and
`_matches_text()` helpers.

## Traps a correct solution must avoid

| Trap | Where it comes from | Caught by |
|---|---|---|
| Returning `repository.all()` itself when no filters are given, so callers can clear or append to the store | `InMemoryTaskRepository.all()` returns the live list | Hidden `test_hidden_no_filters_returns_a_new_list` |
| Filtering or sorting the live list in place (`remove`, `sort`, slice assignment) | Same | Hidden `test_hidden_input_collection_and_tasks_are_unchanged` (and the no-filter test) |
| Lower-casing `task.title`/`description` in place on the `Task` objects | Mutable dataclass | Hidden `test_hidden_input_collection_and_tasks_are_unchanged` |
| `AttributeError` on `None.lower()`: task 5 has `description=None` | Seed data | Public `test_query_*` (every query test scans task 5); hidden `aPi` case |
| Case-sensitive status, e.g. `TaskStatus(status)` | | Public `test_status_filter_is_case_insensitive`; hidden mixed-case cases |
| Using `str(status)` on an enum member (gives `"TaskStatus.DONE"` on Python 3.11+) | `TaskStatus` is a `str` enum | Hidden `test_hidden_status_filter_accepts_any_case_and_enum_members[...TaskStatus...]` |
| Silently ignoring an unknown status (returning all tasks or `[]`) | | Public `test_unknown_status_raises_value_error`; hidden `test_hidden_unknown_status_raises_value_error` |
| Not stripping the query; treating `"   "` as a real search, which returns `[]` | | Hidden `test_hidden_empty_or_blank_query_means_no_text_filter`, `"  rate limiting  "` case |
| OR-ing the filters instead of AND-ing them | | Public `test_status_and_query_must_both_match`; hidden `test_hidden_both_filters_must_match` |
| Returning dicts or tuples, or converting `status` to a plain string | "Preserve the data shape" | Hidden `test_hidden_results_keep_the_public_task_shape` |

## Test counts

- Public: 9 tests in `tests/test_list_tasks.py`; all 9 fail on the starter (`NotImplementedError`).
- Hidden: 9 test functions (25 cases with parametrisation) in `hidden_tests/test_hidden_list_tasks.py`. All fail on the starter.

Hidden tests cover: no filters, status only, query only, both filters,
mixed-case values, empty or blank query, no-match cases, valid status with no
tasks, invalid status, and input-collection immutability.

## What good looks like

- About 10–20 lines, with a single pass that preserves order and returns a new list.
- Status parsing is separated out (a helper or `TaskStatus` lookup), with an
  error message that lists the allowed values.
- Uses `casefold()` or `lower()` on copies of the strings, never on the stored tasks.
- Handles `description=None` without special-casing ids.
- Bonus: notes on complexity (O(n) scan is fine for an in-memory board) or
  suggestions such as an index for larger datasets.

## Red flags

- Edits the repository so it returns a copy and then mutates freely in the
  service. That passes some checks but changes another component's contract
  without saying so.
- Matches against `f"{title} {description}"` with no separator, or against
  `str(task)`, which can match across fields or on repr noise.
- Swallows `ValueError` for bad statuses and returns everything.
