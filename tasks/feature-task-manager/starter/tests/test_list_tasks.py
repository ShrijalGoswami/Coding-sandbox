"""Public tests for ``TaskService.list_tasks``.

All tests run against the demo board from ``seed_tasks()``:

    id  status       title
    1   done         Set up CI pipeline
    2   in_progress  Design login page
    3   todo         Fix password reset email
    4   todo         Write API docs
    5   in_progress  Add rate limiting to API      (no description)
    6   done         Archive old sprint boards
    7   todo         Investigate flaky login test
"""

import pytest

from task_manager import InMemoryTaskRepository, Task, TaskService, seed_tasks


@pytest.fixture
def service() -> TaskService:
    return TaskService(InMemoryTaskRepository(seed_tasks()))


def ids(tasks: list[Task]) -> list[int]:
    return [task.id for task in tasks]


def test_no_filters_returns_every_task_in_order(service: TaskService) -> None:
    assert ids(service.list_tasks()) == [1, 2, 3, 4, 5, 6, 7]


def test_status_filter_returns_only_matching_tasks(service: TaskService) -> None:
    assert ids(service.list_tasks(status="done")) == [1, 6]


def test_status_filter_is_case_insensitive(service: TaskService) -> None:
    assert ids(service.list_tasks(status="IN_PROGRESS")) == [2, 5]


def test_query_matches_title(service: TaskService) -> None:
    assert ids(service.list_tasks(query="rate limiting")) == [5]


def test_query_matches_description_ignoring_case(service: TaskService) -> None:
    assert ids(service.list_tasks(query="EXPIRE")) == [3]


def test_query_searches_title_and_description(service: TaskService) -> None:
    assert ids(service.list_tasks(query="login")) == [2, 7]


def test_status_and_query_must_both_match(service: TaskService) -> None:
    assert ids(service.list_tasks(status="todo", query="login")) == [7]


def test_no_match_returns_an_empty_list(service: TaskService) -> None:
    result = service.list_tasks(query="kubernetes")

    assert result == []
    assert isinstance(result, list)


def test_unknown_status_raises_value_error(service: TaskService) -> None:
    with pytest.raises(ValueError):
        service.list_tasks(status="archived")
