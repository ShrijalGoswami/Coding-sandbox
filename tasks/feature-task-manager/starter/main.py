"""Command-line demo for the task board.

Usage::

    python main.py                           # board overview + example filters
    python main.py --status done             # tasks in one status (any letter case)
    python main.py --query login             # search titles and descriptions
    python main.py --status todo --query api # both filters
"""

import argparse
from collections.abc import Sequence

from task_manager import InMemoryTaskRepository, Task, TaskService

#: Calls shown when the script is run without arguments.
EXAMPLES: list[dict[str, str]] = [
    {},
    {"status": "done"},
    {"status": "IN_PROGRESS"},
    {"query": "login"},
    {"status": "todo", "query": "API"},
    {"query": "kubernetes"},
    {"status": "archived"},
]


def format_task(task: Task) -> str:
    assignee = task.assignee or "unassigned"
    return f"#{task.id:<3}[{task.status.value:<11}] {task.title}  ({assignee})"


def show(service: TaskService, filters: dict[str, str]) -> None:
    """Print the result of ``service.list_tasks(**filters)``, or the error it raised."""
    arguments = ", ".join(f"{name}={value!r}" for name, value in filters.items())
    print(f"list_tasks({arguments})")
    try:
        tasks = service.list_tasks(**filters)  # type: ignore[arg-type]
    except Exception as exc:  # show the error and keep the demo going
        print(f"  {type(exc).__name__}: {exc}")
    else:
        if not tasks:
            print("  (no matching tasks)")
        for task in tasks:
            print(f"  {format_task(task)}")
    print()


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Browse the demo task board.")
    parser.add_argument("--status", help="todo, in_progress or done (any letter case)")
    parser.add_argument(
        "--query", help="text to look for in task titles and descriptions"
    )
    args = parser.parse_args(argv)

    repository = InMemoryTaskRepository()
    service = TaskService(repository)

    if args.status is not None or args.query is not None:
        filters = {
            name: value
            for name, value in (("status", args.status), ("query", args.query))
            if value is not None
        }
        show(service, filters)
        return 0

    counts = ", ".join(
        f"{status.value}: {count}"
        for status, count in service.count_by_status().items()
    )
    print(f"Task board ({counts})")
    for task in repository.all():
        print(f"  {format_task(task)}")
    print()
    for filters in EXAMPLES:
        show(service, filters)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
