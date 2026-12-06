"""Validate the assessment task packages under ``tasks/`` (dev-only, stdlib only).

For every task directory (one containing ``task.json``) this script checks:

1. manifest: ``task.json`` has exactly the expected keys and types, its id
   matches the folder name, the run/test commands have the expected shape, and
   every ``open_files`` / ``protected_paths`` entry exists in ``starter/``.
2. layout: required files exist; ``pytest.ini`` has the required settings;
   hidden tests are named ``test_hidden_*.py`` with no ``__init__.py`` and no
   basename clashes with public tests; nothing in ``starter/`` refers to the
   hidden tests; ``solution/`` only holds files that differ from the starter
   and stays out of protected paths; no ``__pycache__``/``.pyc`` junk.
3. starter public tests: ``pytest tests`` on a copy of ``starter/`` exits 1
   (some tests fail, none error out during collection).
4. starter + hidden tests: ``pytest tests hidden_tests`` on the starter
   exits 1 too (the evaluator suite detects the gaps).
5. solution + hidden tests: ``solution/`` overlaid on the starter, then
   ``pytest tests hidden_tests`` exits 0.
6. run on starter / run on solution: the manifest's ``run.argv`` exits 0
   within the time limit and prints no traceback.

Every check runs in a fresh temporary copy, so the task folders are never
modified. Usage (from the repository root)::

    .venv/Scripts/python scripts/validate_tasks.py              # all tasks
    .venv/Scripts/python scripts/validate_tasks.py api-development

Exits 0 when every check passes and 1 otherwise.
"""

from __future__ import annotations

import argparse
import fnmatch
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
TASKS_DIR = REPO_ROOT / "tasks"

PYTEST_ARGV = ["-m", "pytest", "-q", "-p", "no:cacheprovider"]
RUN_TIMEOUT_SECONDS = 10
TEST_TIMEOUT_SECONDS = 120
#: Target for the solution's full (public + hidden) test run; reported, not enforced,
#: because interpreter start-up time varies a lot between machines.
TEST_BUDGET_SECONDS = 3.0

MANIFEST_TYPES: dict[str, type] = {
    "id": str,
    "version": int,
    "title": str,
    "type": str,
    "language": str,
    "difficulty": str,
    "estimated_minutes": int,
    "summary": str,
    "acceptance_criteria": list,
    "open_files": list,
    "run": dict,
    "test": dict,
    "protected_paths": list,
}
TASK_TYPES = {"debugging", "feature", "api"}
EXPECTED_TEST_ARGV = ["python", "-m", "pytest"]
REQUIRED_PYTEST_INI_LINES = ("[pytest]", "pythonpath = .", "testpaths = tests")
JUNK_DIR_NAMES = {"__pycache__", ".pytest_cache"}
JUNK_SUFFIXES = {".pyc", ".pyo"}
HIDDEN_TEST_PATTERN = "test_hidden_*.py"


@dataclass
class Check:
    task: str
    name: str
    ok: bool
    detail: str = ""
    output: str = ""


@dataclass
class ProcessResult:
    returncode: int | None  # None when the process timed out
    output: str
    seconds: float


# --- helpers -----------------------------------------------------------------


def child_env() -> dict[str, str]:
    """Environment for child processes: no stray pytest/Python path settings, no bytecode."""
    env = {
        key: value
        for key, value in os.environ.items()
        if key not in {"PYTEST_ADDOPTS", "PYTHONPATH"}
    }
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    return env


def run_process(argv: list[str], cwd: Path, timeout: float) -> ProcessResult:
    started = time.perf_counter()
    try:
        completed = subprocess.run(
            argv,
            check=False,
            cwd=cwd,
            env=child_env(),
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            timeout=timeout,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
    except subprocess.TimeoutExpired as exc:
        partial = (
            exc.output
            if isinstance(exc.output, str)
            else (exc.output or b"").decode("utf-8", "replace")
        )
        return ProcessResult(None, partial, time.perf_counter() - started)
    return ProcessResult(
        completed.returncode, completed.stdout, time.perf_counter() - started
    )


def resolve_argv(argv: list[str]) -> list[str]:
    """Replace a leading ``python`` with the interpreter running this script."""
    return [sys.executable, *argv[1:]] if argv and argv[0] == "python" else list(argv)


def pytest_summary(output: str) -> str:
    """Return pytest's final 'N failed, M passed' fragment, or a short fallback."""
    for line in reversed(output.strip().splitlines()):
        if re.search(
            r"\d+ (passed|failed|error|errors|skipped|deselected)\b|no tests ran", line
        ):
            return re.sub(r"=+", "", line).strip()
    return "no pytest summary"


def is_junk(path: Path) -> bool:
    return path.name in JUNK_DIR_NAMES or path.suffix in JUNK_SUFFIXES


def files_under(root: Path) -> list[Path]:
    """All files below ``root`` (relative paths), skipping junk."""
    if not root.is_dir():
        return []
    return sorted(
        path.relative_to(root)
        for path in root.rglob("*")
        if path.is_file()
        and not any(is_junk(Path(part)) for part in path.relative_to(root).parts)
    )


def is_safe_relative(path: str) -> bool:
    pure = PurePosixPath(path)
    return (
        bool(path)
        and not pure.is_absolute()
        and ".." not in pure.parts
        and "\\" not in path
        and ":" not in path
    )


@contextmanager
def workspace(
    task_dir: Path, *, with_solution: bool, with_hidden: bool
) -> Iterator[Path]:
    """Yield a temporary copy of ``starter/`` (optionally + solution overlay + hidden tests)."""
    ignore = shutil.ignore_patterns(
        *JUNK_DIR_NAMES, *(f"*{suffix}" for suffix in JUNK_SUFFIXES)
    )
    with tempfile.TemporaryDirectory(
        prefix=f"task-{task_dir.name}-", ignore_cleanup_errors=True
    ) as tmp:
        root = Path(tmp) / "workspace"
        shutil.copytree(task_dir / "starter", root, ignore=ignore)
        if with_solution:
            shutil.copytree(
                task_dir / "solution", root, ignore=ignore, dirs_exist_ok=True
            )
        if with_hidden:
            shutil.copytree(
                task_dir / "hidden_tests", root / "hidden_tests", ignore=ignore
            )
        yield root


# --- static checks -------------------------------------------------------------


def load_manifest(task_dir: Path) -> tuple[dict[str, Any] | None, list[str]]:
    try:
        manifest = json.loads((task_dir / "task.json").read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return None, [f"cannot read task.json: {exc}"]
    if not isinstance(manifest, dict):
        return None, ["task.json must contain a JSON object"]
    return manifest, []


def check_manifest(task_dir: Path, manifest: dict[str, Any]) -> list[str]:
    problems: list[str] = []
    starter = task_dir / "starter"

    missing = sorted(MANIFEST_TYPES.keys() - manifest.keys())
    unexpected = sorted(manifest.keys() - MANIFEST_TYPES.keys())
    if missing:
        problems.append(f"missing keys: {missing}")
    if unexpected:
        problems.append(f"unexpected keys: {unexpected}")
    for key, expected_type in MANIFEST_TYPES.items():
        value = manifest.get(key)
        if key in manifest and (
            not isinstance(value, expected_type) or isinstance(value, bool)
        ):
            problems.append(
                f"{key} must be {expected_type.__name__}, got {type(value).__name__}"
            )
    if problems:
        return problems

    if manifest["id"] != task_dir.name:
        problems.append(
            f"id {manifest['id']!r} does not match folder name {task_dir.name!r}"
        )
    if manifest["version"] < 1:
        problems.append("version must be >= 1")
    if manifest["type"] not in TASK_TYPES:
        problems.append(f"type must be one of {sorted(TASK_TYPES)}")
    if manifest["language"] != "python":
        problems.append("language must be 'python'")
    if manifest["estimated_minutes"] <= 0:
        problems.append("estimated_minutes must be positive")
    for key in ("title", "summary", "difficulty"):
        if not manifest[key].strip():
            problems.append(f"{key} must not be blank")
    for key in ("acceptance_criteria", "open_files", "protected_paths"):
        items = manifest[key]
        if not items or not all(
            isinstance(item, str) and item.strip() for item in items
        ):
            problems.append(f"{key} must be a non-empty list of non-blank strings")

    run = manifest["run"]
    if set(run) != {"label", "argv"}:
        problems.append("run must have exactly the keys 'label' and 'argv'")
    elif not (
        isinstance(run["argv"], list)
        and run["argv"]
        and all(isinstance(a, str) for a in run["argv"])
    ):
        problems.append("run.argv must be a non-empty list of strings")
    elif (
        run["argv"][0] != "python"
        or len(run["argv"]) != 2
        or not (starter / run["argv"][1]).is_file()
    ):
        problems.append("run.argv must be ['python', '<script in starter/>']")

    test = manifest["test"]
    if set(test) != {"label", "argv", "target_glob"}:
        problems.append(
            "test must have exactly the keys 'label', 'argv' and 'target_glob'"
        )
    else:
        if test["argv"] != EXPECTED_TEST_ARGV:
            problems.append(f"test.argv must be exactly {EXPECTED_TEST_ARGV}")
        starter_files = [path.as_posix() for path in files_under(starter)]
        if not isinstance(test["target_glob"], str) or not fnmatch.filter(
            starter_files, test["target_glob"]
        ):
            problems.append("test.target_glob matches no starter file")

    for key, must_be_file in (("open_files", True), ("protected_paths", False)):
        for entry in manifest[key] if isinstance(manifest[key], list) else []:
            if not isinstance(entry, str) or not is_safe_relative(entry):
                problems.append(
                    f"{key} entry {entry!r} is not a safe relative POSIX path"
                )
            elif not (starter / entry).exists() or (
                must_be_file and not (starter / entry).is_file()
            ):
                problems.append(f"{key} entry {entry!r} does not exist in starter/")
    return problems


def check_layout(task_dir: Path, manifest: dict[str, Any]) -> list[str]:
    problems: list[str] = []
    starter, hidden, solution = (
        task_dir / "starter",
        task_dir / "hidden_tests",
        task_dir / "solution",
    )

    for required in (
        starter / "README_TASK.md",
        starter / "pytest.ini",
        task_dir / "EVALUATOR_NOTES.md",
    ):
        if not required.is_file():
            problems.append(f"missing {required.relative_to(task_dir).as_posix()}")

    ini = starter / "pytest.ini"
    if ini.is_file():
        lines = {line.strip() for line in ini.read_text(encoding="utf-8").splitlines()}
        for required_line in REQUIRED_PYTEST_INI_LINES:
            if required_line not in lines:
                problems.append(f"pytest.ini lacks the line {required_line!r}")

    public_tests = sorted((starter / "tests").glob("test_*.py"))
    if not public_tests:
        problems.append("starter/tests has no test_*.py files")

    hidden_files = files_under(hidden)
    if not hidden_files:
        problems.append("hidden_tests/ is missing or empty")
    for path in hidden_files:
        if path.name == "__init__.py":
            problems.append(
                f"hidden_tests/{path.as_posix()} must not exist (no __init__.py)"
            )
        elif path.suffix == ".py" and not fnmatch.fnmatch(
            path.name, HIDDEN_TEST_PATTERN
        ):
            problems.append(
                f"hidden_tests/{path.as_posix()} is not named {HIDDEN_TEST_PATTERN}"
            )
    clashes = {path.name for path in hidden_files} & {
        path.name for path in public_tests
    }
    if clashes:
        problems.append(f"hidden and public test basenames clash: {sorted(clashes)}")

    for path in files_under(starter):
        if (
            fnmatch.fnmatch(path.name, HIDDEN_TEST_PATTERN)
            or path.parts[0] == "hidden_tests"
        ):
            problems.append(f"starter/{path.as_posix()} looks like a hidden test")
        elif path.suffix in {".py", ".md", ".ini", ".txt", ".json"}:
            text = (starter / path).read_text(encoding="utf-8", errors="replace")
            if "hidden_tests" in text or "test_hidden" in text:
                problems.append(f"starter/{path.as_posix()} mentions the hidden tests")

    solution_files = files_under(solution)
    if not solution_files:
        problems.append("solution/ is missing or empty")
    protected = [
        PurePosixPath(p)
        for p in manifest.get("protected_paths", [])
        if isinstance(p, str)
    ]
    for path in solution_files:
        posix = PurePosixPath(path.as_posix())
        if any(posix == p or p in posix.parents for p in protected):
            problems.append(f"solution/{posix} overrides a protected path")
        starter_copy = starter / path
        if (
            starter_copy.is_file()
            and starter_copy.read_bytes() == (solution / path).read_bytes()
        ):
            problems.append(f"solution/{posix} is identical to the starter file")

    junk = [path for path in task_dir.rglob("*") if is_junk(path)]
    if junk:
        problems.append(
            f"remove build junk: {[p.relative_to(task_dir).as_posix() for p in junk][:5]}"
        )
    return problems


# --- dynamic checks --------------------------------------------------------------


def pytest_check(
    task: str,
    task_dir: Path,
    name: str,
    *,
    with_solution: bool,
    with_hidden: bool,
    expect_exit: int,
) -> Check:
    targets = ["tests", "hidden_tests"] if with_hidden else ["tests"]
    with workspace(
        task_dir, with_solution=with_solution, with_hidden=with_hidden
    ) as root:
        result = run_process(
            [sys.executable, *PYTEST_ARGV, *targets], root, TEST_TIMEOUT_SECONDS
        )
    if result.returncode is None:
        return Check(
            task, name, False, f"timed out after {TEST_TIMEOUT_SECONDS}s", result.output
        )
    detail = f"exit {result.returncode}: {pytest_summary(result.output)} ({result.seconds:.1f}s)"
    if expect_exit == 0 and result.seconds > TEST_BUDGET_SECONDS:
        detail += f" [over {TEST_BUDGET_SECONDS:.0f}s budget]"
    ok = result.returncode == expect_exit
    return Check(
        task,
        name,
        ok,
        detail if ok else f"expected exit {expect_exit}; {detail}",
        result.output,
    )


def run_check(
    task: str, task_dir: Path, name: str, argv: list[str], *, with_solution: bool
) -> Check:
    with workspace(task_dir, with_solution=with_solution, with_hidden=False) as root:
        result = run_process(resolve_argv(argv), root, RUN_TIMEOUT_SECONDS)
    if result.returncode is None:
        return Check(
            task,
            name,
            False,
            f"did not finish within {RUN_TIMEOUT_SECONDS}s",
            result.output,
        )
    traceback = "Traceback (most recent call last)" in result.output
    ok = result.returncode == 0 and not traceback and bool(result.output.strip())
    lines = len(result.output.splitlines())
    detail = f"exit {result.returncode}, {lines} lines, {'TRACEBACK' if traceback else 'no traceback'} ({result.seconds:.1f}s)"
    return Check(task, name, ok, detail, result.output)


def validate_task(task_dir: Path) -> list[Check]:
    task = task_dir.name
    manifest, problems = load_manifest(task_dir)
    if manifest is None:
        return [Check(task, "manifest", False, "; ".join(problems))]
    problems = check_manifest(task_dir, manifest)
    checks = [Check(task, "manifest", not problems, "; ".join(problems))]
    if problems:
        return checks
    problems = check_layout(task_dir, manifest)
    checks.append(Check(task, "layout", not problems, "; ".join(problems)))
    if problems:
        return checks

    checks.append(
        pytest_check(
            task,
            task_dir,
            "starter: public tests fail",
            with_solution=False,
            with_hidden=False,
            expect_exit=1,
        )
    )
    checks.append(
        pytest_check(
            task,
            task_dir,
            "starter: public+hidden fail",
            with_solution=False,
            with_hidden=True,
            expect_exit=1,
        )
    )
    checks.append(
        pytest_check(
            task,
            task_dir,
            "solution: public+hidden pass",
            with_solution=True,
            with_hidden=True,
            expect_exit=0,
        )
    )
    run_argv = manifest["run"]["argv"]
    checks.append(
        run_check(task, task_dir, "run on starter", run_argv, with_solution=False)
    )
    checks.append(
        run_check(task, task_dir, "run on solution", run_argv, with_solution=True)
    )
    return checks


# --- reporting ---------------------------------------------------------------------


def print_table(checks: list[Check]) -> None:
    task_width = max([len("TASK"), *(len(check.task) for check in checks)])
    name_width = max([len("CHECK"), *(len(check.name) for check in checks)])
    print(f"{'TASK':<{task_width}}  {'CHECK':<{name_width}}  RESULT  DETAIL")
    print(f"{'-' * task_width}  {'-' * name_width}  ------  {'-' * 40}")
    for check in checks:
        result = "PASS" if check.ok else "FAIL"
        print(
            f"{check.task:<{task_width}}  {check.name:<{name_width}}  {result:<6}  {check.detail}"
        )


def print_failure_output(checks: list[Check], max_lines: int = 40) -> None:
    for check in checks:
        if check.ok or not check.output.strip():
            continue
        lines = check.output.rstrip().splitlines()
        print(
            f"\n--- {check.task} / {check.name}: last {min(max_lines, len(lines))} lines of output ---"
        )
        print("\n".join(lines[-max_lines:]))


def discover_tasks(selected: list[str]) -> list[Path]:
    if selected:
        return [TASKS_DIR / name for name in selected]
    return sorted(path.parent for path in TASKS_DIR.glob("*/task.json"))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Validate assessment task packages under tasks/."
    )
    parser.add_argument(
        "tasks",
        nargs="*",
        help="task ids to validate (default: every folder with a task.json)",
    )
    args = parser.parse_args(argv)

    task_dirs = discover_tasks(args.tasks)
    if not task_dirs:
        print(f"No tasks found under {TASKS_DIR}")
        return 1

    checks: list[Check] = []
    for task_dir in task_dirs:
        if not (task_dir / "task.json").is_file():
            checks.append(
                Check(task_dir.name, "manifest", False, "task.json not found")
            )
            continue
        checks.extend(validate_task(task_dir))

    print(f"Python: {sys.executable} ({sys.version.split()[0]})\n")
    print_table(checks)
    print_failure_output(checks)
    failed = [check for check in checks if not check.ok]
    print()
    if failed:
        print(
            f"FAIL: {len(failed)} of {len(checks)} checks failed across {len(task_dirs)} task(s)."
        )
        return 1
    print(f"PASS: all {len(checks)} checks passed across {len(task_dirs)} task(s).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
