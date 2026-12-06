"""Task registry: trusted task definitions loaded from TASKS_DIR at startup.

Public data (manifest, README_TASK.md, starter files) is served to candidates. hidden_tests/ is kept
server-side for grading. solution/ and EVALUATOR_NOTES.md are never loaded.
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from pathlib import Path

log = logging.getLogger("api.tasks")


@dataclass(frozen=True)
class TaskDefinition:
    id: str
    version: int
    title: str
    type: str
    language: str
    difficulty: str
    estimated_minutes: int
    summary: str
    acceptance_criteria: list[str]
    open_files: list[str]
    run_label: str
    test_label: str
    test_target_glob: str
    protected_paths: list[str]
    instructions: str
    starter_files: dict[str, str]
    hidden_tests: dict[str, str]


def _read_tree(root: Path) -> dict[str, str]:
    files: dict[str, str] = {}
    if not root.is_dir():
        return files
    for path in sorted(root.rglob("*")):
        if path.is_file() and "__pycache__" not in path.parts and path.suffix != ".pyc":
            files[path.relative_to(root).as_posix()] = path.read_text(encoding="utf-8")
    return files


def load_task(task_dir: Path) -> TaskDefinition:
    manifest = json.loads((task_dir / "task.json").read_text(encoding="utf-8"))
    starter = _read_tree(task_dir / "starter")
    hidden = {f"hidden_tests/{p}": c for p, c in _read_tree(task_dir / "hidden_tests").items()}
    return TaskDefinition(
        id=manifest["id"],
        version=int(manifest.get("version", 1)),
        title=manifest["title"],
        type=manifest["type"],
        language=manifest["language"],
        difficulty=manifest["difficulty"],
        estimated_minutes=int(manifest["estimated_minutes"]),
        summary=manifest["summary"],
        acceptance_criteria=list(manifest["acceptance_criteria"]),
        open_files=[p for p in manifest.get("open_files", []) if p in starter],
        run_label=manifest["run"]["label"],
        test_label=manifest["test"]["label"],
        test_target_glob=manifest["test"].get("target_glob", "tests/test_*.py"),
        protected_paths=list(manifest.get("protected_paths", [])),
        instructions=starter.get("README_TASK.md", ""),
        starter_files=starter,
        hidden_tests=hidden,
    )


class TaskRegistry:
    def __init__(self, tasks_dir: Path) -> None:
        self.tasks: dict[str, TaskDefinition] = {}
        order = ["debugging-basics", "feature-task-manager", "api-development"]
        dirs = sorted((d for d in tasks_dir.iterdir() if (d / "task.json").is_file()),
                      key=lambda d: (order.index(d.name) if d.name in order else 99, d.name))
        for d in dirs:
            task = load_task(d)
            self.tasks[task.id] = task
        log.info("loaded %d tasks from %s: %s", len(self.tasks), tasks_dir, list(self.tasks))

    def get(self, task_id: str) -> TaskDefinition | None:
        return self.tasks.get(task_id)

    def all(self) -> list[TaskDefinition]:
        return list(self.tasks.values())
