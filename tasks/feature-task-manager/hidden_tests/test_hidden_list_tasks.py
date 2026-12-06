"""Evaluator-only tests for the feature-task-manager task. Never shipped to candidates."""

import copy

import pytest

from task_manager import (
    InMemoryTaskRepository,
    Task,
    TaskService,
    TaskStatus,
    seed_tasks,
)

ALL_IDS = [1, 2, 3, 4, 5, 6, 7]


@pytest.fixture
def tasks() -> list[Task]:
    return seed_tasks()


@pytest.fixture
def repository(tasks: list[Task]) -> InMemoryTaskRepository:
    return InMemoryTaskRepository(tasks)


@pytest.fixture
def service(repository: InMemoryTaskRepository) -> TaskService:
    return TaskService(repository)


def ids(result: list[Task]) -> list[int]:
    return [task.id for task in result]


# --- No filters -------------------------------------------------------------


def test_hidden_no_filters_returns_a_new_list(
    service: TaskService, repository: InMemoryTaskRepository
) -> None:
    result = service.list_tasks()
    explicit_none = service.list_tasks(status=None, query=None)

    assert ids(result) == ALL_IDS
    assert ids(explicit_none) == ALL_IDS
    assert result is not repository.all(), (
        "must return a new list, not the repository's internal list"
    )

    result.clear()
    result.append(Task(id=99, title="caller-owned"))
    assert ids(repository.all()) == ALL_IDS, (
        "modifying the returned list must not affect the repository"
    )


# --- Status only ------------------------------------------------------------


@pytest.mark.parametrize(
    ("status", "expected"),
    [
        ("todo", [3, 4, 7]),
        ("ToDo", [3, 4, 7]),
        ("DONE", [1, 6]),
        ("in_PROGRESS", [2, 5]),
        (TaskStatus.DONE, [1, 6]),
        (TaskStatus.IN_PROGRESS, [2, 5]),
    ],
)
def test_hidden_status_filter_accepts_any_case_and_enum_members(
    service: TaskService, status: TaskStatus | str, expected: list[int]
) -> None:
    assert ids(service.list_tasks(status=status)) == expected


@pytest.mark.parametrize("status", ["complete", "Done!", "in progress", "archived"])
def test_hidden_unknown_status_raises_value_error(
    service: TaskService, status: str
) -> None:
    with pytest.raises(ValueError):
        service.list_tasks(status=status)


def test_hidden_valid_status_with_no_tasks_returns_empty_list() -> None:
    only_todo = [
        Task(id=1, title="Draft roadmap"),
        Task(id=2, title="Book venue", description="Offsite"),
    ]
    service = TaskService(InMemoryTaskRepository(only_todo))

    assert service.list_tasks(status="done") == []
    assert service.list_tasks(status="IN_PROGRESS") == []


# --- Query only -------------------------------------------------------------


@pytest.mark.parametrize(
    ("query", "expected"),
    [
        ("aPi", [4, 5]),  # titles only; task 5 has no description
        ("Cold Storage", [6]),  # description only, multi-word
        ("  rate limiting  ", [5]),  # surrounding whitespace ignored
        ("LOGIN", [2, 7]),
    ],
)
def test_hidden_query_is_case_insensitive_over_title_and_description(
    service: TaskService, query: str, expected: list[int]
) -> None:
    assert ids(service.list_tasks(query=query)) == expected


@pytest.mark.parametrize("query", ["", "   ", "\t\n"])
def test_hidden_empty_or_blank_query_means_no_text_filter(
    service: TaskService, query: str
) -> None:
    assert ids(service.list_tasks(query=query)) == ALL_IDS
    assert ids(service.list_tasks(status="done", query=query)) == [1, 6]


# --- Both filters -----------------------------------------------------------


@pytest.mark.parametrize(
    ("status", "query", "expected"),
    [
        ("in_progress", "API", [5]),
        ("TODO", "api", [4]),
        ("done", "login", []),  # query matches, status does not
        ("todo", "kubernetes", []),  # status matches, query does not
    ],
)
def test_hidden_both_filters_must_match(
    service: TaskService, status: str, query: str, expected: list[int]
) -> None:
    assert ids(service.list_tasks(status=status, query=query)) == expected


# --- Data shape and immutability --------------------------------------------


def test_hidden_input_collection_and_tasks_are_unchanged(
    service: TaskService, tasks: list[Task]
) -> None:
    snapshot = copy.deepcopy(tasks)
    identities = [id(task) for task in tasks]

    service.list_tasks()
    service.list_tasks(status="DONE")
    service.list_tasks(query="Login")
    service.list_tasks(status="todo", query="  API ")
    service.list_tasks(query="nothing matches this")

    assert tasks == snapshot, (
        "tasks (titles, descriptions, statuses...) must not be modified"
    )
    assert [id(task) for task in tasks] == identities, (
        "the stored list must keep the same objects in the same order"
    )


def test_hidden_results_keep_the_public_task_shape(service: TaskService) -> None:
    result = service.list_tasks(status="in_progress", query="rate")

    assert type(result) is list
    assert len(result) == 1
    task = result[0]
    assert isinstance(task, Task)
    assert task == Task(
        id=5,
        title="Add rate limiting to API",
        description=None,
        status=TaskStatus.IN_PROGRESS,
        assignee="sam",
        tags=["backend"],
    )
    assert task.status is TaskStatus.IN_PROGRESS
