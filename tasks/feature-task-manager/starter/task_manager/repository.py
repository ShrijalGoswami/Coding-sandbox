"""In-memory storage for tasks."""

from task_manager.models import Task, TaskStatus


class InMemoryTaskRepository:
    """Keeps tasks in a list, in insertion order.

    The repository stores the list it is given *by reference* (fixtures and
    the seed loader rely on this), so code above it must never modify that
    list, or the tasks in it, except through repository methods.
    """

    def __init__(self, tasks: list[Task] | None = None) -> None:
        self._tasks: list[Task] = tasks if tasks is not None else seed_tasks()

    def all(self) -> list[Task]:
        """Return the stored tasks in insertion order.

        For speed this is the live internal list, not a copy. Treat it as
        read-only: do not sort, filter in place, append to or clear it.
        """
        return self._tasks

    def get(self, task_id: int) -> Task | None:
        """Return the task with ``task_id``, or ``None`` if there is none."""
        return next((task for task in self._tasks if task.id == task_id), None)

    def add(self, task: Task) -> Task:
        """Store ``task``. Raises ``ValueError`` if its id is already taken."""
        if self.get(task.id) is not None:
            raise ValueError(f"a task with id {task.id} already exists")
        self._tasks.append(task)
        return task

    def next_id(self) -> int:
        """Return an id that no stored task uses yet."""
        return max((task.id for task in self._tasks), default=0) + 1


def seed_tasks() -> list[Task]:
    """Return a fresh copy of the demo board used by the CLI and the tests."""
    return [
        Task(
            id=1,
            title="Set up CI pipeline",
            description="Run unit tests and lint on every pull request.",
            status=TaskStatus.DONE,
            assignee="priya",
            tags=["devops"],
        ),
        Task(
            id=2,
            title="Design login page",
            description="Mobile-first layout for the new auth flow.",
            status=TaskStatus.IN_PROGRESS,
            assignee="marco",
            tags=["frontend", "auth"],
        ),
        Task(
            id=3,
            title="Fix password reset email",
            description="Reset links expire after 5 minutes instead of 24 hours.",
            status=TaskStatus.TODO,
            assignee="priya",
            tags=["auth", "bug"],
        ),
        Task(
            id=4,
            title="Write API docs",
            description="Document the /tasks endpoints with request and response examples.",
            status=TaskStatus.TODO,
            tags=["docs"],
        ),
        Task(
            id=5,
            title="Add rate limiting to API",
            description=None,
            status=TaskStatus.IN_PROGRESS,
            assignee="sam",
            tags=["backend"],
        ),
        Task(
            id=6,
            title="Archive old sprint boards",
            description="Move boards older than one year to cold storage.",
            status=TaskStatus.DONE,
            assignee="marco",
        ),
        Task(
            id=7,
            title="Investigate flaky login test",
            description="test_login_redirect fails about once in 20 CI runs.",
            status=TaskStatus.TODO,
            assignee="sam",
            tags=["bug", "testing"],
        ),
    ]
