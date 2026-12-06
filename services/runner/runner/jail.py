"""Per-job launcher. Executed as a separate process by the runner supervisor; never imported.

Starts as root inside the runner container, then, in this order:
  1. applies resource limits (CPU, memory, file size, processes, open files, no core dumps)
  2. drops to the job's unprivileged UID/GID (one UID per concurrency slot)
  3. sets PR_SET_NO_NEW_PRIVS so the job can never regain privileges
  4. installs a seccomp-BPF filter: no network sockets, no namespaces, no ptrace, no mount, ...
  5. execs the task command with a scrubbed environment

Stdlib only, single-threaded, so it is safe to call setuid() and prctl() here.
Exit codes 125/127 mean the sandbox itself failed to start the job.
"""

from __future__ import annotations

import ctypes
import json
import os
import platform
import resource
import struct
import sys

PR_SET_NO_NEW_PRIVS = 38
PR_SET_SECCOMP = 22
SECCOMP_MODE_FILTER = 2

SECCOMP_RET_KILL_PROCESS = 0x80000000
SECCOMP_RET_ERRNO = 0x00050000
SECCOMP_RET_ALLOW = 0x7FFF0000

EPERM = 1
EACCES = 13
ENOSYS = 38
AF_UNIX = 1

# Any CLONE_NEW* flag: NEWNS | NEWCGROUP | NEWUTS | NEWIPC | NEWUSER | NEWPID | NEWNET
CLONE_NAMESPACE_MASK = 0x00020000 | 0x02000000 | 0x04000000 | 0x08000000 | 0x10000000 | 0x20000000 | 0x40000000

# Classic BPF opcodes
BPF_LD_W_ABS = 0x20
BPF_JEQ_K = 0x15
BPF_JGE_K = 0x35
BPF_JSET_K = 0x45
BPF_RET_K = 0x06

# struct seccomp_data offsets (little-endian; low 32 bits of args[0])
OFF_NR = 0
OFF_ARCH = 4
OFF_ARG0_LO = 16

ARCHES = {
    "x86_64": {
        "audit_arch": 0xC000003E,
        "x32_guard": True,
        "socket": 41,
        "socketpair": 53,
        "clone": 56,
        "clone3": 435,
        "deny": {
            "ptrace": 101, "mount": 165, "umount2": 166, "swapon": 167, "swapoff": 168,
            "reboot": 169, "sethostname": 170, "setdomainname": 171, "init_module": 175,
            "delete_module": 176, "chroot": 161, "pivot_root": 155, "acct": 163,
            "kexec_load": 246, "add_key": 248, "request_key": 249, "keyctl": 250,
            "unshare": 272, "perf_event_open": 298, "name_to_handle_at": 303,
            "open_by_handle_at": 304, "setns": 308, "process_vm_readv": 310,
            "process_vm_writev": 311, "finit_module": 313, "kexec_file_load": 320, "bpf": 321,
            "userfaultfd": 323, "io_uring_setup": 425, "io_uring_enter": 426,
            "io_uring_register": 427, "open_tree": 428, "move_mount": 429, "fsopen": 430,
            "fsconfig": 431, "fsmount": 432, "fspick": 433, "mount_setattr": 442,
        },
    },
    "aarch64": {
        "audit_arch": 0xC00000B7,
        "x32_guard": False,
        "socket": 198,
        "socketpair": 199,
        "clone": 220,
        "clone3": 435,
        "deny": {
            "ptrace": 117, "mount": 40, "umount2": 39, "swapon": 224, "swapoff": 225,
            "reboot": 142, "sethostname": 161, "setdomainname": 162, "init_module": 105,
            "delete_module": 106, "chroot": 51, "pivot_root": 41, "acct": 89,
            "kexec_load": 104, "add_key": 217, "request_key": 218, "keyctl": 219,
            "unshare": 97, "perf_event_open": 241, "name_to_handle_at": 264,
            "open_by_handle_at": 265, "setns": 268, "process_vm_readv": 270,
            "process_vm_writev": 271, "finit_module": 273, "kexec_file_load": 294, "bpf": 280,
            "userfaultfd": 282, "io_uring_setup": 425, "io_uring_enter": 426,
            "io_uring_register": 427, "open_tree": 428, "move_mount": 429, "fsopen": 430,
            "fsconfig": 431, "fsmount": 432, "fspick": 433, "mount_setattr": 442,
        },
    },
}


def _stmt(code: int, k: int) -> bytes:
    return struct.pack("HBBI", code, 0, 0, k)


def _jump(code: int, k: int, jt: int, jf: int) -> bytes:
    return struct.pack("HBBI", code, jt, jf, k)


def build_filter(machine: str) -> bytes:
    """Return the seccomp-BPF program for this CPU architecture."""
    spec = ARCHES[machine]
    prog: list[bytes] = [
        _stmt(BPF_LD_W_ABS, OFF_ARCH),
        _jump(BPF_JEQ_K, spec["audit_arch"], 1, 0),
        _stmt(BPF_RET_K, SECCOMP_RET_KILL_PROCESS),
        _stmt(BPF_LD_W_ABS, OFF_NR),
    ]
    if spec["x32_guard"]:
        prog += [_jump(BPF_JGE_K, 0x40000000, 0, 1), _stmt(BPF_RET_K, SECCOMP_RET_ERRNO | ENOSYS)]
    for nr in sorted(spec["deny"].values()):
        prog += [_jump(BPF_JEQ_K, nr, 0, 1), _stmt(BPF_RET_K, SECCOMP_RET_ERRNO | EPERM)]
    # clone3 passes flags in a struct we cannot inspect: report ENOSYS so libc falls back to clone().
    prog += [_jump(BPF_JEQ_K, spec["clone3"], 0, 1), _stmt(BPF_RET_K, SECCOMP_RET_ERRNO | ENOSYS)]
    prog += [
        _jump(BPF_JEQ_K, spec["socket"], 3, 0),      # -> socket domain check
        _jump(BPF_JEQ_K, spec["socketpair"], 2, 0),  # -> socket domain check
        _jump(BPF_JEQ_K, spec["clone"], 5, 0),       # -> clone flags check
        _stmt(BPF_RET_K, SECCOMP_RET_ALLOW),
        # socket domain check: only AF_UNIX is allowed (no TCP/UDP/raw/netlink/packet)
        _stmt(BPF_LD_W_ABS, OFF_ARG0_LO),
        _jump(BPF_JEQ_K, AF_UNIX, 0, 1),
        _stmt(BPF_RET_K, SECCOMP_RET_ALLOW),
        _stmt(BPF_RET_K, SECCOMP_RET_ERRNO | EACCES),
        # clone flags check: refuse any new namespace
        _stmt(BPF_LD_W_ABS, OFF_ARG0_LO),
        _jump(BPF_JSET_K, CLONE_NAMESPACE_MASK, 0, 1),
        _stmt(BPF_RET_K, SECCOMP_RET_ERRNO | EPERM),
        _stmt(BPF_RET_K, SECCOMP_RET_ALLOW),
    ]
    return b"".join(prog)


class _SockFprog(ctypes.Structure):
    _fields_ = [("len", ctypes.c_ushort), ("filter", ctypes.c_void_p)]


def _libc() -> ctypes.CDLL:
    libc = ctypes.CDLL(None, use_errno=True)
    libc.prctl.argtypes = [ctypes.c_int, ctypes.c_ulong, ctypes.c_ulong, ctypes.c_ulong, ctypes.c_ulong]
    libc.prctl.restype = ctypes.c_int
    return libc


def set_no_new_privs(libc: ctypes.CDLL) -> None:
    if libc.prctl(PR_SET_NO_NEW_PRIVS, 1, 0, 0, 0) != 0:
        raise OSError(ctypes.get_errno(), "prctl(PR_SET_NO_NEW_PRIVS) failed")


def install_seccomp(libc: ctypes.CDLL) -> None:
    machine = platform.machine()
    if machine not in ARCHES:
        raise OSError(EPERM, f"no seccomp policy for architecture {machine!r}")
    program = build_filter(machine)
    buf = ctypes.create_string_buffer(program, len(program))
    fprog = _SockFprog(len(program) // 8, ctypes.cast(buf, ctypes.c_void_p))
    if libc.prctl(PR_SET_SECCOMP, SECCOMP_MODE_FILTER, ctypes.addressof(fprog), 0, 0) != 0:
        raise OSError(ctypes.get_errno(), "prctl(PR_SET_SECCOMP) failed")


def apply_limits(limits: dict[str, int]) -> None:
    cpu = int(limits["cpu_seconds"])
    resource.setrlimit(resource.RLIMIT_CPU, (cpu, cpu + 1))
    resource.setrlimit(resource.RLIMIT_AS, (limits["memory_bytes"], limits["memory_bytes"]))
    resource.setrlimit(resource.RLIMIT_FSIZE, (limits["file_size_bytes"], limits["file_size_bytes"]))
    resource.setrlimit(resource.RLIMIT_NPROC, (limits["max_processes"], limits["max_processes"]))
    resource.setrlimit(resource.RLIMIT_NOFILE, (limits["max_open_files"], limits["max_open_files"]))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))


def _fail(code: int, message: str) -> None:
    os.write(2, f"[sandbox] {message}\n".encode("utf-8", "replace"))
    os._exit(code)


def main() -> None:
    cfg = json.loads(sys.argv[1])
    try:
        apply_limits(cfg["limits"])
        os.setgroups([])
        os.setgid(cfg["gid"])
        os.setuid(cfg["uid"])
        if os.getuid() == 0 or os.geteuid() == 0:
            raise OSError(EPERM, "privilege drop did not take effect")
        libc = _libc()
        set_no_new_privs(libc)
        if cfg["seccomp"]:
            install_seccomp(libc)
        os.chdir(cfg["cwd"])
        os.umask(0o077)
    except Exception as exc:
        _fail(125, f"sandbox setup failed: {exc}")
    try:
        os.execve(cfg["argv"][0], cfg["argv"], cfg["env"])
    except OSError as exc:
        _fail(127, f"could not start {cfg['argv'][0]!r}: {exc.strerror}")


if __name__ == "__main__":
    main()
