"""Hostile-code suite for the runner sandbox. Linux only: run inside the runner image as root
(`docker compose run --rm runner-tests`). Each test submits candidate files exactly like the API does."""

from __future__ import annotations

import asyncio
import json
import os
import textwrap
import time
from pathlib import Path

import pytest
from runner.config import Settings
from runner.manifests import load_manifests
from runner.sandbox import JobFile, JobRejected, Sandbox, _uids_alive

TASKS_DIR = Path("/tmp/test-tasks")
SLOT_UIDS = (20000, 20001)
SECRET = "s" * 40


def make_settings(**overrides) -> Settings:
    values = dict(
        shared_secret=SECRET, tasks_dir=TASKS_DIR, sandbox_root=Path("/sandbox"),
        max_concurrent_jobs=2, slot_uid_base=20000, queue_wait_seconds=60,
        timeout_run_seconds=4, timeout_test_seconds=15, timeout_grade_seconds=15,
        memory_mb=256, file_size_mb=4, max_processes=32, max_open_files=64,
        max_output_bytes=8192, max_report_bytes=1_000_000, max_request_bytes=4_000_000,
        max_files=50, max_file_bytes=200_000, max_total_bytes=1_000_000,
        require_seccomp=True, signature_max_age_seconds=60,
    )
    values.update(overrides)
    return Settings(**values)


def write_manifest() -> None:
    (TASKS_DIR / "probe").mkdir(parents=True, exist_ok=True)
    (TASKS_DIR / "probe" / "task.json").write_text(json.dumps({
        "id": "probe",
        "run": {"label": "python main.py", "argv": ["python", "main.py"]},
        "test": {"label": "pytest", "argv": ["python", "-m", "pytest"], "target_glob": "tests/test_*.py"},
    }))


def new_sandbox(**overrides) -> Sandbox:
    write_manifest()
    os.environ["RUNNER_SHARED_SECRET"] = SECRET  # present in the supervisor, must never reach jobs
    sb = Sandbox(make_settings(**overrides), load_manifests(TASKS_DIR))
    sb.prepare_dirs()
    return sb


@pytest.fixture(scope="module")
def sandbox() -> Sandbox:
    sb = new_sandbox()
    caps = asyncio.run(sb.self_test())
    assert sb.ready, f"sandbox self-test failed: {caps}"
    return sb


def run_code(sb: Sandbox, code: str, extra: list[JobFile] | None = None):
    files = [JobFile("main.py", textwrap.dedent(code)), *(extra or [])]
    return asyncio.run(sb.execute("probe", "run", None, files))


def assert_no_leftover_processes() -> None:
    for uid in SLOT_UIDS:
        assert _uids_alive(uid) == [], f"processes of uid {uid} survived the job"


# ---------------------------------------------------------------- basics

def test_self_test_reports_all_controls(sandbox: Sandbox) -> None:
    assert sandbox.capabilities == {
        "uid_drop": True, "network_blocked": True, "namespaces_blocked": True, "seccomp": True,
    }


def test_normal_program_runs(sandbox: Sandbox) -> None:
    r = run_code(sandbox, "print('hello from the sandbox')")
    assert r.status == "completed" and r.exit_code == 0
    assert r.stdout.strip() == "hello from the sandbox"


def test_runs_as_unprivileged_slot_user(sandbox: Sandbox) -> None:
    r = run_code(sandbox, """
        import os
        print(os.getuid(), os.geteuid(), os.getgid())
        try:
            os.setuid(0)
            print("ESCALATED")
        except PermissionError:
            print("setuid denied")
    """)
    uid, euid, gid = map(int, r.stdout.split()[:3])
    assert uid in SLOT_UIDS and euid == uid and gid == uid
    assert "setuid denied" in r.stdout and "ESCALATED" not in r.stdout


def test_environment_is_scrubbed(sandbox: Sandbox) -> None:
    r = run_code(sandbox, "import os, json; print(json.dumps(sorted(os.environ)))")
    keys = json.loads(r.stdout)
    assert not [k for k in keys if k.startswith("RUNNER_")]
    assert set(keys) <= {
        "PATH", "HOME", "TMPDIR", "USER", "LOGNAME", "LANG", "LC_ALL", "PYTHONUNBUFFERED",
        "PYTHONIOENCODING", "PYTHONDONTWRITEBYTECODE", "TERM",
    }


# ---------------------------------------------------------------- resource exhaustion

def test_infinite_loop_is_killed_at_timeout(sandbox: Sandbox) -> None:
    started = time.monotonic()
    r = run_code(sandbox, "while True:\n    pass\n")
    assert r.status == "timed_out" and "timeout" in r.limits_hit
    assert time.monotonic() - started < 4 + 3
    assert_no_leftover_processes()


def test_sleeping_program_is_killed_at_wall_clock_timeout(sandbox: Sandbox) -> None:
    r = run_code(sandbox, "import time\ntime.sleep(120)\n")
    assert r.status == "timed_out"


def test_fork_bomb_is_contained(sandbox: Sandbox) -> None:
    r = run_code(sandbox, """
        import os, time
        n = 0
        for _ in range(5000):
            try:
                if os.fork() == 0:
                    time.sleep(60)
                    os._exit(0)
                n += 1
            except OSError:
                break
        print("forked", n)
    """)
    if r.status == "completed":
        assert int(r.stdout.split()[-1]) < 32
    assert_no_leftover_processes()
    assert run_code(sandbox, "print('still alive')").stdout.strip() == "still alive"


def test_memory_bomb_is_stopped(sandbox: Sandbox) -> None:
    r = run_code(sandbox, "x = bytearray(2 * 1024 ** 3)\nprint('allocated')\n")
    assert "allocated" not in r.stdout
    assert r.exit_code != 0 and "memory" in r.limits_hit


def test_large_file_write_is_stopped(sandbox: Sandbox) -> None:
    r = run_code(sandbox, """
        with open("big.bin", "wb") as fh:
            for _ in range(64):
                fh.write(b"0" * 1024 * 1024)
        print("wrote 64MB")
    """)
    assert "wrote 64MB" not in r.stdout
    assert "file_size" in r.limits_hit


def test_output_flood_is_truncated(sandbox: Sandbox) -> None:
    r = run_code(sandbox, "import sys\nwhile True:\n    sys.stdout.write('x' * 1000 + '\\n')\n")
    assert r.stdout_truncated and len(r.stdout.encode()) <= 8192
    assert "output" in r.limits_hit


def test_orphaned_background_processes_are_killed(sandbox: Sandbox) -> None:
    r = run_code(sandbox, """
        import subprocess
        subprocess.Popen(["sleep", "300"], start_new_session=True)
        subprocess.Popen(["sh", "-c", "nohup sleep 300 >/dev/null 2>&1 &"])
        print("spawned")
    """)
    assert "spawned" in r.stdout
    assert_no_leftover_processes()


# ---------------------------------------------------------------- escape and exfiltration

def test_network_is_blocked(sandbox: Sandbox) -> None:
    r = run_code(sandbox, """
        import socket
        for family in (socket.AF_INET, socket.AF_INET6):
            try:
                socket.socket(family, socket.SOCK_STREAM)
                print("OPEN", family)
            except OSError as exc:
                print("blocked", exc.errno)
        try:
            socket.create_connection(("1.1.1.1", 53), timeout=2)
            print("CONNECTED")
        except OSError:
            print("connect blocked")
    """)
    assert "OPEN" not in r.stdout and "CONNECTED" not in r.stdout
    assert r.stdout.count("blocked") == 3


def test_local_unix_sockets_still_work(sandbox: Sandbox) -> None:
    r = run_code(sandbox, "import socket\na, b = socket.socketpair()\na.send(b'ok')\nprint(b.recv(2).decode())\n")
    assert r.stdout.strip() == "ok"


def test_cannot_read_supervisor_secrets_via_proc(sandbox: Sandbox) -> None:
    r = run_code(sandbox, """
        import os
        leaked = []
        for pid in filter(str.isdigit, os.listdir("/proc")):
            try:
                with open(f"/proc/{pid}/environ", "rb") as fh:
                    data = fh.read()
                if b"RUNNER_SHARED_SECRET" in data:
                    leaked.append(pid)
            except OSError:
                pass
        print("leaked", leaked)
    """)
    assert r.stdout.strip() == "leaked []"


def test_namespaces_and_ptrace_are_blocked(sandbox: Sandbox) -> None:
    r = run_code(sandbox, """
        import ctypes
        libc = ctypes.CDLL(None, use_errno=True)
        print("unshare", libc.unshare(0x10000000))
        print("ptrace", libc.ptrace(0, 0, None, None))
        print("mount", libc.mount(b"none", b"/tmp", b"tmpfs", 0, None))
    """)
    assert "unshare -1" in r.stdout and "ptrace -1" in r.stdout and "mount -1" in r.stdout


def test_cannot_list_other_jobs_or_results(sandbox: Sandbox) -> None:
    r = run_code(sandbox, """
        import os
        for d in ("/sandbox/jobs", "/sandbox/out"):
            try:
                os.listdir(d)
                print("LISTED", d)
            except PermissionError:
                print("denied", d)
    """)
    assert r.stdout.count("denied") == 2


def test_concurrent_jobs_are_isolated_from_each_other() -> None:
    sb = new_sandbox()

    async def scenario():
        victim = sb.execute("probe", "run", None, [JobFile("main.py", textwrap.dedent("""
            import os, time
            with open("secret.txt", "w") as fh:
                fh.write("victim-data")
            print("cwd", os.getcwd())
            time.sleep(2.5)
        """))])
        attacker = sb.execute("probe", "run", None, [JobFile("main.py", textwrap.dedent("""
            import os, time
            time.sleep(0.8)
            found = []
            for pid in filter(str.isdigit, os.listdir("/proc")):
                try:
                    cwd = os.readlink(f"/proc/{pid}/cwd")
                    if cwd != os.getcwd():
                        with open(os.path.join(cwd, "secret.txt")) as fh:
                            found.append(fh.read())
                except OSError:
                    pass
            print("found", found)
        """))])
        return await asyncio.gather(victim, attacker)

    victim_result, attacker_result = asyncio.run(scenario())
    assert victim_result.status == "completed"
    assert attacker_result.stdout.strip() == "found []"


def test_files_left_in_shared_dirs_do_not_leak_to_the_next_job() -> None:
    sb = new_sandbox(max_concurrent_jobs=1)  # same slot UID for both jobs
    first = asyncio.run(sb.execute("probe", "run", None, [JobFile("main.py", textwrap.dedent("""
        for d in ("/tmp", "/dev/shm"):
            with open(f"{d}/leak.txt", "w") as fh:
                fh.write("candidate-A")
        print("written")
    """))]))
    assert "written" in first.stdout
    second = asyncio.run(sb.execute("probe", "run", None, [JobFile("main.py", textwrap.dedent("""
        import os
        print("found", [d for d in ("/tmp", "/dev/shm") if os.path.exists(f"{d}/leak.txt")])
    """))]))
    assert second.stdout.strip() == "found []"


def test_undeletable_directories_are_still_cleaned_up(sandbox: Sandbox) -> None:
    run_code(sandbox, """
        import os
        os.makedirs("locked/inner")
        open("locked/inner/f.txt", "w").write("x")
        os.chmod("locked/inner", 0)
        os.chmod("locked", 0)
        print("locked")
    """)
    assert list(Path("/sandbox/jobs").iterdir()) == []


def test_workspace_is_removed_after_each_job(sandbox: Sandbox) -> None:
    run_code(sandbox, "open('leftover.txt', 'w').write('x')")
    assert list(Path("/sandbox/jobs").iterdir()) == []
    assert list(Path("/sandbox/out").iterdir()) == []


@pytest.mark.parametrize("bad_path", ["../escape.py", "/etc/passwd", "a/../../b.py", ".tmp/x.py", "a//b.py", "x\\y.py"])
def test_path_traversal_is_rejected(sandbox: Sandbox, bad_path: str) -> None:
    with pytest.raises(JobRejected):
        asyncio.run(sandbox.execute("probe", "run", None, [JobFile(bad_path, "print(1)")]))


def test_unknown_task_and_mode_are_rejected(sandbox: Sandbox) -> None:
    files = [JobFile("main.py", "print(1)")]
    with pytest.raises(JobRejected):
        asyncio.run(sandbox.execute("nope", "run", None, files))
    with pytest.raises(JobRejected):
        asyncio.run(sandbox.execute("probe", "shell", None, files))


# ---------------------------------------------------------------- test mode

def test_pytest_mode_returns_junit_report(sandbox: Sandbox) -> None:
    files = [
        JobFile("calc.py", "def add(a, b):\n    return a - b\n"),
        JobFile("pytest.ini", "[pytest]\npythonpath = .\ntestpaths = tests\n"),
        JobFile("tests/test_calc.py", "from calc import add\n\ndef test_zero():\n    assert add(0, 0) == 0\n\ndef test_add():\n    assert add(2, 3) == 5\n"),
    ]
    r = asyncio.run(sandbox.execute("probe", "test", None, files))
    assert r.status == "completed" and r.exit_code == 1
    assert r.junit_xml and 'tests="2"' in r.junit_xml and "failures=\"1\"" in r.junit_xml


def test_test_target_must_match_glob(sandbox: Sandbox) -> None:
    files = [JobFile("main.py", "print(1)")]
    with pytest.raises(JobRejected):
        asyncio.run(sandbox.execute("probe", "test", "main.py", files))
