"""Application service for the team task board."""

from task_manager.models import Task, TaskStatus
from task_manager.repository import InMemoryTaskRepository


class TaskNotFoundError(LookupError):
    """Raised when a task id does not exist."""


class TaskService:
    """Use cases for the task board.

    The CLI (``main.py``) and, later, the HTTP API call this class; business
    rules live here so they are shared by every entry point.
    """

    def __init__(self, repository: InMemoryTaskRepository | None = None) -> None:
        self._repository = (
            repository if repository is not None else InMemoryTaskRepository()
        )

    def get_task(self, task_id: int) -> Task:
        """Return one task or raise :class:`TaskNotFoundError`."""
        task = self._repository.get(task_id)
        if task is None:
            raise TaskNotFoundError(f"task {task_id} does not exist")
        return task

    def create_task(
        self,
        title: str,
        description: str | None = None,
        *,
        assignee: str | None = None,
        tags: list[str] | None = None,
    ) -> Task:
        """Create a new ``todo`` task. Raises ``ValueError`` for a blank title."""
        if not title or not title.strip():
            raise ValueError("title must not be blank")
        task = Task(
            id=self._repository.next_id(),
            title=title.strip(),
            description=description,
            assignee=assignee,
            tags=list(tags or []),
        )
        return self._repository.add(task)

    def count_by_status(self) -> dict[TaskStatus, int]:
        """Return how many tasks are in each status (every status is present)."""
        counts = {status: 0 for status in TaskStatus}
        for task in self._repository.all():
            counts[task.status] += 1
        return counts

    def list_tasks(
        self,
        status: TaskStatus | str | None = None,
        query: str | None = None,
    ) -> list[Task]:
        """Return the tasks that match every supplied filter.

        Args:
            status: Keep only tasks in this status. Accepts a ``TaskStatus`` or
                its value as a string in any letter case (``"done"``,
                ``"DONE"``, ``"In_Progress"``). ``None`` means any status.
                Anything else (e.g. ``"archived"``) raises ``ValueError``.
            query: Keep only tasks whose title *or* description contains this
                text, ignoring letter case. Surrounding whitespace is ignored,
                and ``None``, ``""`` or a whitespace-only string means "no text
                filter". Tasks without a description can still match on their
                title.

        Returns:
            A new list of the matching ``Task`` objects, in repository order.
            Callers may modify the returned list freely. The list is empty
            when nothing matches.

        Raises:
            ValueError: If ``status`` is not a known task status.

        The repository's list and the tasks in it are never modified.
        """
        wanted_status = None if status is None else _parse_status(status)
        needle = (query or "").strip().casefold()
        return [
            task
            for task in self._repository.all()
            if (wanted_status is None or task.status == wanted_status)
            and (not needle or _matches_text(task, needle))
        ]


def _parse_status(value: TaskStatus | str) -> TaskStatus:
    """Resolve a status filter, case-insensitively, or raise ``ValueError``."""
    if isinstance(value, TaskStatus):
        return value
    if isinstance(value, str):
        normalized = value.strip().lower()
        for status in TaskStatus:
            if status.value == normalized:
                return status
    allowed = ", ".join(status.value for status in TaskStatus)
    raise ValueError(f"unknown status {value!r}; expected one of: {allowed}")


def _matches_text(task: Task, needle: str) -> bool:
    """True if ``needle`` (already case-folded) occurs in the title or description."""
    return any(
        needle in text.casefold() for text in (task.title, task.description) if text
    )
