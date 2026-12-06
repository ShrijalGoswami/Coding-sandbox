"""Trusted task manifests baked into the runner image (task.json only; no starter, solution or hidden tests).

The runner resolves the command for (task_id, mode) itself, so even the API cannot ask it to run an
arbitrary command line.
"""

from __future__ import annotations

import fnmatch
import json
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class TaskCommands:
    task_id: str
    run_argv: tuple[str, ...]
    test_argv: tuple[str, ...]
    test_target_glob: str


def load_manifests(tasks_dir: Path) -> dict[str, TaskCommands]:
    manifests: dict[str, TaskCommands] = {}
    for path in sorted(tasks_dir.glob("*/task.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        manifests[data["id"]] = TaskCommands(
            task_id=data["id"],
            run_argv=tuple(data["run"]["argv"]),
            test_argv=tuple(data["test"]["argv"]),
            test_target_glob=data["test"].get("target_glob", "tests/test_*.py"),
        )
    return manifests


PYTEST_FLAGS = ("-q", "--color=yes", "-p", "no:cacheprovider", "-o", "junit_family=xunit2")


def resolve_argv(cmds: TaskCommands, mode: str, target: str | None, report_path: str) -> list[str]:
    if mode == "run":
        return list(cmds.run_argv)
    argv = [*cmds.test_argv, *PYTEST_FLAGS, f"--junitxml={report_path}"]
    if mode == "test":
        if target is not None:
            if not fnmatch.fnmatch(target, cmds.test_target_glob):
                raise ValueError(f"test target must match {cmds.test_target_glob}")
            argv.append(target)
        return argv
    if mode == "grade":
        return [*argv, "tests", "hidden_tests"]
    raise ValueError(f"unknown mode {mode!r}")
