"""Per-job cleanup helper. Executed as a separate process by the supervisor; never imported.

Runs the privileged-free half of the job lifecycle *as the slot user*, so the supervisor needs no
CAP_KILL / CAP_DAC_OVERRIDE / CAP_FOWNER (Render and other PaaS hosts don't grant them):

  1. drop to the slot UID/GID
  2. kill(-1, SIGKILL) until no live process of that UID remains (a process may always signal its own UID)
  3. optionally read the JUnit report (O_NOFOLLOW, regular file, size-capped) and print it as JSON
  4. delete anything the slot user left in shared world-writable dirs (/tmp, /dev/shm, ...), so the
     next job on the same slot (a different candidate) cannot read it
  5. optionally empty the job directory (the slot user owns everything in it)

The supervisor then removes the now-empty job directory itself (it owns the parent directory).
"""

from __future__ import annotations

import json
import os
import shutil
import signal
import stat
import sys
import time


def _alive(uid: int) -> bool:
    me = os.getpid()
    for entry in os.scandir("/proc"):
        if not entry.name.isdigit() or int(entry.name) == me:
            continue
        try:
            with open(f"/proc/{entry.name}/status", encoding="ascii", errors="ignore") as fh:
                zombie = False
                for line in fh:
                    if line.startswith("State:"):
                        zombie = line.split()[1] in {"Z", "X"}
                    elif line.startswith("Uid:"):
                        if not zombie and str(uid) in line.split()[1:]:
                            return True
                        break
        except OSError:
            continue
    return False


def _kill_all(uid: int) -> None:
    for _ in range(100):
        try:
            os.kill(-1, signal.SIGKILL)  # every process this UID may signal, except ourselves
        except ProcessLookupError:
            return
        if not _alive(uid):
            return
        time.sleep(0.01)


def _read_report(path: str, limit: int) -> str | None:
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    except OSError:
        return None
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode) or st.st_size == 0 or st.st_size > limit:
            return None
        return os.read(fd, limit).decode("utf-8", errors="replace")
    finally:
        os.close(fd)


SHARED_DIRS = ("/tmp", "/var/tmp", "/dev/shm", "/run/lock")


def _make_removable(path: str) -> None:
    """Restore owner permissions on a tree first: a job may chmod 000 its own dirs to resist deletion."""
    stack = [path]
    while stack:
        current = stack.pop()
        try:
            os.chmod(current, 0o700)
            stack.extend(e.path for e in os.scandir(current) if e.is_dir(follow_symlinks=False))
        except OSError:
            continue


def _remove(entry: os.DirEntry) -> None:
    try:
        if entry.is_dir(follow_symlinks=False):
            _make_removable(entry.path)
            shutil.rmtree(entry.path, ignore_errors=True)
        else:
            os.unlink(entry.path)
    except OSError:
        pass


def _empty_dir(path: str, *, only_uid: int | None = None) -> None:
    try:
        entries = list(os.scandir(path))
    except OSError:
        return
    for entry in entries:
        try:
            if only_uid is not None and entry.stat(follow_symlinks=False).st_uid != only_uid:
                continue
        except OSError:
            continue
        _remove(entry)


def main() -> None:
    cfg = json.loads(sys.argv[1])
    uid, gid = cfg["uid"], cfg["gid"]
    os.setgroups([])
    os.setgid(gid)
    os.setuid(uid)
    if os.getuid() == 0:
        sys.exit(1)
    _kill_all(uid)
    out: dict[str, str | None] = {"report": None}
    if cfg.get("report_path"):
        out["report"] = _read_report(cfg["report_path"], int(cfg.get("report_limit", 1_048_576)))
    for shared in SHARED_DIRS:
        _empty_dir(shared, only_uid=uid)
    if cfg.get("job_dir"):
        _make_removable(cfg["job_dir"])
        _empty_dir(cfg["job_dir"])
    sys.stdout.write(json.dumps(out))


if __name__ == "__main__":
    main()
