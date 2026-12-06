"""Domain model for the team task board."""

from dataclasses import dataclass, field
from enum import Enum


class TaskStatus(str, Enum):
    """Where a task is in its lifecycle.

    The values are the canonical lower-case spellings used in storage and in
    the public API: ``"todo"``, ``"in_progress"`` and ``"done"``.
    """

    TODO = "todo"
    IN_PROGRESS = "in_progress"
    DONE = "done"


@dataclass
class Task:
    """A unit of work on the board.

    This dataclass *is* the public data shape: the CLI, reports and API
    serializers read these attributes directly, so service methods return
    ``Task`` instances (not dicts, tuples or other types).

    Attributes:
        id: Unique, positive identifier assigned by the repository.
        title: Short summary shown on the board. Never blank.
        description: Optional longer text; ``None`` when not provided.
        status: Current lifecycle state.
        assignee: Username of the owner, or ``None`` if unassigned.
        tags: Free-form labels, e.g. ``["bug", "auth"]``.
    """

    id: int
    title: str
    description: str | None = None
    status: TaskStatus = TaskStatus.TODO
    assignee: str | None = None
    tags: list[str] = field(default_factory=list)
