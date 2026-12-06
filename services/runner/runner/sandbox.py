"""Job supervisor: slot allocation, per-job directories, launching, timeouts, cleanup, result collection.

Layout per job (all under the runner's own filesystem, never a host mount):
  /sandbox/jobs/<job_id>/   0700, owned by the slot UID: the candidate's files (the job's cwd)
  /sandbox/out/<job_id>/    0711, owned by root: stdout/stderr (root-owned, written via inherited fds)
                            and report.xml (pre-created, owned by the slot UID). The slot user cannot
                            create files or symlinks here, so collecting results never follows a
                            candidate-controlled link.
"""

from __future__ import annotations

import asyncio
import contextlib
import json
import logging
import os
import re
import shutil
import signal
import subprocess
import sys
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath

from .config import Settings
from .manifests import TaskCommands, resolve_argv

log = logging.getLogger("runner.sandbox")

JAIL_PATH = str(Path(__file__).with_name("jail.py"))
REAPER_PATH = str(Path(__file__).with_name("reaper.py"))
PYTHON = "/usr/local/bin/python"
PATH_RE = re.compile(r"^[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)*$")
RESERVED_TOP_LEVEL = {".tmp"}


class JobRejected(ValueError):
    """The job request is invalid (bad path, too large, unknown task or mode)."""


class RunnerBusy(RuntimeError):
    """No execution slot became free in time."""


@dataclass
class JobFile:
    path: str
    content: str


@dataclass
class JobResult:
    status: str  # completed | failed | timed_out
    exit_code: int | None
    stdout: str
    stderr: str
    stdout_truncated: bool
    stderr_truncated: bool
    duration_ms: int
    limits_hit: list[str] = field(default_factory=list)
    junit_xml: str | None = None


def validate_files(files: list[JobFile], settings: Settings) -> None:
    if len(files) > settings.max_files:
        raise JobRejected(f"too many files (max {settings.max_files})")
    total = 0
    seen: set[str] = set()
    for f in files:
        p = f.path
        if len(p) > 200 or not PATH_RE.match(p):
            raise JobRejected(f"invalid path: {p!r}")
        parts = PurePosixPath(p).parts
        if any(part in {".", ".."} for part in parts) or parts[0] in RESERVED_TOP_LEVEL:
            raise JobRejected(f"invalid path: {p!r}")
        if p in seen:
            raise JobRejected(f"duplicate path: {p!r}")
        seen.add(p)
        size = len(f.content.encode("utf-8"))
        if size > settings.max_file_bytes:
            raise JobRejected(f"file too large: {p!r}")
        total += size
    if total > settings.max_total_bytes:
        raise JobRejected("workspace too large")
    # A path cannot be both a file and a directory.
    for p in seen:
        for parent in PurePosixPath(p).parents:
            if str(parent) in seen:
                raise JobRejected(f"path conflicts with a file: {p!r}")


def _uids_alive(uid: int) -> list[int]:
    pids: list[int] = []
    for entry in os.scandir("/proc"):
        if not entry.name.isdigit():
            continue
        try:
            with open(f"/proc/{entry.name}/status", encoding="ascii", errors="ignore") as fh:
                zombie = False
                for line in fh:
                    if line.startswith("State:"):
                        zombie = line.split()[1] in {"Z", "X"}  # already dead; init (tini) reaps it
                    elif line.startswith("Uid:"):
                        if not zombie and str(uid) in line.split()[1:]:
                            pids.append(int(entry.name))
                        break
        except (FileNotFoundError, ProcessLookupError, PermissionError):
            continue
    return pids


def reap(uid: int, *, job_dir: Path | None = None, report_path: Path | None = None,
         report_limit: int = 1_048_576) -> str | None:
    """Run reaper.py as the slot user: kill all its processes, delete what it left in shared temp dirs,
    optionally read the JUnit report and empty the job directory. Returns the report text, if requested.

    Doing this as the slot user (not root) means the supervisor needs no CAP_KILL, CAP_DAC_OVERRIDE or
    CAP_FOWNER, which PaaS hosts such as Render do not grant."""
    cfg = {
        "uid": uid,
        "gid": uid,
        "job_dir": str(job_dir) if job_dir else None,
        "report_path": str(report_path) if report_path else None,
        "report_limit": report_limit,
    }
    try:
        res = subprocess.run(
            [sys.executable, "-B", "-s", REAPER_PATH, json.dumps(cfg)],
            capture_output=True,
            timeout=30,
            close_fds=True,
            env={"PATH": "/usr/local/bin:/usr/bin:/bin", "LANG": "C.UTF-8"},
        )
    except subprocess.TimeoutExpired:
        log.error("reaper timed out for uid %s", uid)
        return None
    if res.returncode != 0:
        log.error("reaper failed for uid %s: %s", uid, res.stderr.decode(errors="replace")[-500:])
        return None
    try:
        return json.loads(res.stdout or b"{}").get("report")
    except ValueError:
        return None


def kill_uid(uid: int) -> None:
    """Kill every process owned by `uid` (no-op when none are running)."""
    if _uids_alive(uid):
        reap(uid)


def _read_capped(path: Path, limit: int) -> tuple[str, bool]:
    with open(path, "rb") as fh:
        data = fh.read(limit + 1)
    truncated = len(data) > limit
    return data[:limit].decode("utf-8", errors="replace"), truncated


class Sandbox:
    def __init__(self, settings: Settings, manifests: dict[str, TaskCommands]) -> None:
        self.settings = settings
        self.manifests = manifests
        self._slots: asyncio.Queue[int] = asyncio.Queue()
        for i in range(settings.max_concurrent_jobs):
            self._slots.put_nowait(i)
        self.capabilities: dict[str, bool] = {}

    # ---------- lifecycle ----------

    def prepare_dirs(self) -> None:
        for d in (self.settings.sandbox_root, self.settings.jobs_dir, self.settings.out_dir):
            d.mkdir(parents=True, exist_ok=True)
            os.chown(d, 0, 0)
            os.chmod(d, 0o711)
        # Remove leftovers from a previous crash (as each slot user, then the now-empty dirs as root).
        for i in range(self.settings.max_concurrent_jobs):
            reap(self.settings.slot_uid_base + i)
        for d in (self.settings.jobs_dir, self.settings.out_dir):
            for child in d.iterdir():
                shutil.rmtree(child, ignore_errors=True)

    async def self_test(self) -> dict[str, bool]:
        """Prove the sandbox primitives work on this host before accepting jobs."""
        probe = (
            "import os, socket, ctypes, json\n"
            "r = {'uid_drop': os.getuid() != 0 and os.geteuid() != 0}\n"
            "try:\n"
            "    socket.socket(socket.AF_INET, socket.SOCK_STREAM)\n"
            "    r['network_blocked'] = False\n"
            "except OSError:\n"
            "    r['network_blocked'] = True\n"
            "libc = ctypes.CDLL(None, use_errno=True)\n"
            "r['namespaces_blocked'] = libc.unshare(0x10000000) != 0\n"
            "print('SELFTEST ' + json.dumps(r))\n"
        )
        caps = {"uid_drop": False, "network_blocked": False, "namespaces_blocked": False}
        try:
            result = await self._execute_argv(
                [PYTHON, "-c", probe], [], timeout=15, seccomp=True, collect_report=False
            )
            for line in result.stdout.splitlines():
                if line.startswith("SELFTEST "):
                    parsed = json.loads(line[len("SELFTEST "):])
                    caps.update({k: bool(parsed.get(k)) for k in caps})
            caps["seccomp"] = result.exit_code == 0 and caps["network_blocked"] and caps["namespaces_blocked"]
            if result.exit_code != 0:
                log.error("sandbox self-test failed: %s", result.stderr.strip()[:500])
        except Exception:
            log.exception("sandbox self-test crashed")
            caps["seccomp"] = False
        self.capabilities = caps
        return caps

    @property
    def ready(self) -> bool:
        if not self.capabilities.get("uid_drop"):
            return False
        if self.settings.require_seccomp and not self.capabilities.get("seccomp"):
            return False
        return True

    # ---------- public API ----------

    async def execute(self, task_id: str, mode: str, target: str | None, files: list[JobFile]) -> JobResult:
        cmds = self.manifests.get(task_id)
        if cmds is None:
            raise JobRejected(f"unknown task {task_id!r}")
        if mode not in {"run", "test", "grade"}:
            raise JobRejected(f"unknown mode {mode!r}")
        if target is not None and target not in {f.path for f in files}:
            raise JobRejected("test target does not exist in the workspace")
        validate_files(files, self.settings)
        report_name = "report.xml"
        try:
            argv = resolve_argv(cmds, mode, target, report_path="__REPORT__")
        except ValueError as exc:
            raise JobRejected(str(exc)) from exc
        return await self._execute_argv(
            argv,
            files,
            timeout=self.settings.timeout_for(mode),
            seccomp=True,
            collect_report=mode in {"test", "grade"},
            report_name=report_name,
        )

    # ---------- internals ----------

    async def _acquire_slot(self) -> int:
        try:
            return await asyncio.wait_for(self._slots.get(), timeout=self.settings.queue_wait_seconds)
        except TimeoutError as exc:
            raise RunnerBusy("all execution slots are busy") from exc

    async def _execute_argv(
        self,
        argv: list[str],
        files: list[JobFile],
        *,
        timeout: int,
        seccomp: bool,
        collect_report: bool,
        report_name: str = "report.xml",
    ) -> JobResult:
        slot = await self._acquire_slot()
        try:
            return await asyncio.to_thread(
                self._run_blocking, slot, argv, files, timeout, seccomp, collect_report, report_name
            )
        finally:
            self._slots.put_nowait(slot)

    def _run_blocking(
        self,
        slot: int,
        argv: list[str],
        files: list[JobFile],
        timeout: int,
        seccomp: bool,
        collect_report: bool,
        report_name: str,
    ) -> JobResult:
        s = self.settings
        uid = gid = s.slot_uid_base + slot
        job_id = uuid.uuid4().hex
        job_dir = s.jobs_dir / job_id
        out_dir = s.out_dir / job_id
        kill_uid(uid)  # nothing from an earlier job may survive into this one
        try:
            # Candidate workspace
            job_dir.mkdir(mode=0o700)
            for f in files:
                dest = job_dir / f.path
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_text(f.content, encoding="utf-8")
            (job_dir / ".tmp").mkdir(exist_ok=True)
            for root, _dirs, filenames in os.walk(job_dir, topdown=False):
                for name in filenames:
                    os.chown(os.path.join(root, name), uid, gid)
                os.chmod(root, 0o700)
                os.chown(root, uid, gid)
            # Result files the candidate cannot redirect
            out_dir.mkdir(mode=0o711)
            stdout_path, stderr_path = out_dir / "stdout", out_dir / "stderr"
            report_path = out_dir / report_name
            report_path.touch(mode=0o600)
            os.chown(report_path, uid, gid)

            final_argv = [a.replace("__REPORT__", str(report_path)) for a in argv]
            if final_argv[0] == "python":
                final_argv = [PYTHON, "-B", "-s", *final_argv[1:]]
            env = {
                "PATH": "/usr/local/bin:/usr/bin:/bin",
                "HOME": str(job_dir),
                "TMPDIR": str(job_dir / ".tmp"),
                "USER": "sandbox",
                "LOGNAME": "sandbox",
                "LANG": "C.UTF-8",
                "LC_ALL": "C.UTF-8",
                "PYTHONUNBUFFERED": "1",
                "PYTHONIOENCODING": "utf-8",
                "PYTHONDONTWRITEBYTECODE": "1",
                "TERM": "xterm-256color",
            }
            jail_cfg = {
                "uid": uid,
                "gid": gid,
                "cwd": str(job_dir),
                "argv": final_argv,
                "env": env,
                "seccomp": seccomp,
                "limits": {
                    "cpu_seconds": timeout,
                    "memory_bytes": s.memory_mb * 1024 * 1024,
                    "file_size_bytes": s.file_size_mb * 1024 * 1024,
                    "max_processes": s.max_processes,
                    "max_open_files": s.max_open_files,
                },
            }
            result = self._spawn_and_wait(jail_cfg, timeout, uid, stdout_path, stderr_path)
            result.junit_xml = reap(uid, job_dir=job_dir, report_path=report_path if collect_report else None,
                                    report_limit=s.max_report_bytes)
            return result
        finally:
            reap(uid, job_dir=job_dir if job_dir.exists() else None)
            with contextlib.suppress(OSError):
                job_dir.rmdir()
            shutil.rmtree(out_dir, ignore_errors=True)

    def _spawn_and_wait(
        self,
        jail_cfg: dict,
        timeout: int,
        uid: int,
        stdout_path: Path,
        stderr_path: Path,
    ) -> JobResult:
        s = self.settings
        limits_hit: list[str] = []
        timed_out = False
        started = time.monotonic()
        with open(stdout_path, "wb") as out, open(stderr_path, "wb") as err:
            os.chmod(stdout_path, 0o600)
            os.chmod(stderr_path, 0o600)
            proc = subprocess.Popen(
                [sys.executable, "-B", "-s", JAIL_PATH, json.dumps(jail_cfg)],
                stdin=subprocess.DEVNULL,
                stdout=out,
                stderr=err,
                start_new_session=True,
                close_fds=True,
                env={"PATH": "/usr/local/bin:/usr/bin:/bin", "LANG": "C.UTF-8"},
            )
            try:
                proc.wait(timeout=timeout)
            except subprocess.TimeoutExpired:
                timed_out = True
                limits_hit.append("timeout")
                reap(uid)  # the job runs as the slot user, so it is killed as that user
                with contextlib.suppress(ProcessLookupError, PermissionError):
                    os.killpg(proc.pid, signal.SIGKILL)
                proc.wait()
        duration_ms = int((time.monotonic() - started) * 1000)

        rc = proc.returncode
        if rc == -signal.SIGXCPU:
            limits_hit.append("cpu_time")
        elif rc == -signal.SIGKILL and not timed_out:
            limits_hit.append("killed")
        if rc == -signal.SIGXFSZ:
            limits_hit.append("file_size")

        stdout, out_trunc = _read_capped(stdout_path, s.max_output_bytes)
        stderr, err_trunc = _read_capped(stderr_path, s.max_output_bytes)
        if out_trunc or err_trunc:
            limits_hit.append("output")
        if "MemoryError" in stderr:
            limits_hit.append("memory")
        if "File too large" in stderr:  # Python ignores SIGXFSZ, so writes fail with EFBIG instead
            limits_hit.append("file_size")

        if timed_out:
            status = "timed_out"
        elif rc in (125, 127) and stderr.startswith("[sandbox]"):
            status = "failed"
        else:
            status = "completed"
        return JobResult(
            status=status,
            exit_code=None if timed_out else rc,
            stdout=stdout,
            stderr=stderr,
            stdout_truncated=out_trunc,
            stderr_truncated=err_trunc,
            duration_ms=duration_ms,
            limits_hit=sorted(set(limits_hit)),
            junit_xml=None,
        )
