# Execution Isolation and Security Plan

## 1. Security objective

Candidate source code is hostile by default. It may contain infinite loops, fork bombs, filesystem traversal attempts, attempts to read environment variables, network access, or output floods. The platform must limit the impact of such code.

The assignment explicitly says:
- Do not execute candidate code directly inside the FastAPI application process.
- Do not expose the host Docker socket.

## 2. Proposed MVP model

Use a dedicated runner service that accepts jobs only from the API over a private network. The runner launches work in a restricted execution environment. The candidate process must not share the API process, API filesystem, credentials, or network permissions.

**Important implementation caveat:** A container alone is not a complete security boundary against hostile code. For a public production service, use a hardened sandbox runtime or a trusted external code-execution provider, and obtain a security review.

## 3. Mandatory controls

### Process and identity
- Run as a dedicated non-root UID/GID.
- Drop Linux capabilities.
- Set `no-new-privileges`.
- Apply seccomp and AppArmor/SELinux profile where supported.
- Limit process count (`pids`).
- Terminate the process group and descendants on timeout.

### Resource limits
- Wall-clock timeout.
- CPU quota.
- Memory limit.
- Process-count limit.
- Workspace disk quota.
- Maximum file count and file size.
- Maximum stdout/stderr bytes.
- Maximum concurrent jobs per session/IP.

### Filesystem
- Fresh temporary workspace for each run.
- Candidate process can write only inside its workspace and designated temporary directories.
- Read-only runtime/base image.
- No host filesystem mounts.
- No Docker socket mount.
- No access to API source, database files, credentials, or other candidates' workspaces.
- Validate paths and reject absolute paths, `..`, null bytes, and symlink escapes.

### Network and secrets
- Disable outbound network for candidate execution.
- Do not pass API keys, database credentials, cloud credentials, or deployment secrets into the candidate environment.
- Runner service itself should be private and authenticated.
- Do not allow candidate code to call runner control endpoints.

### Commands
- Commands are defined in server-side task manifests.
- Client chooses only a task and an allowed mode such as `run` or `test`.
- No arbitrary shell command, image, interpreter flag, or environment override from client.
- Prefer argument arrays and `shell=False` where subprocess is used.

### Output handling
- Cap output size and execution duration.
- Return plain text.
- Escape output in UI; never inject it as HTML.
- Redact known secrets defensively, although secrets should not be present in the first place.

## 4. Runner job contract

Example internal job:
```json
{
  "run_id": "uuid",
  "task_id": "debugging-basics",
  "mode": "test",
  "files": [
    { "path": "src/main.py", "content": "..." }
  ],
  "limits": {
    "timeout_seconds": 8,
    "max_output_bytes": 65536
  }
}
```

The API must not let the client override `limits`; limits are selected by server policy. The runner must resolve the command from a trusted task manifest, not from this job payload.

## 5. Threat model

| Threat | Mitigation |
|---|---|
| Infinite loop | Wall-clock timeout and process-tree termination |
| Memory exhaustion | cgroup/container memory cap |
| Fork bomb | PID/process limit |
| Output flood | Bounded stdout/stderr |
| Path traversal | Canonical path validation and workspace containment |
| Symlink escape | Reject symlinks or resolve and verify every path |
| Network exfiltration | Network disabled |
| Secret theft | No secrets in candidate environment; isolated filesystem |
| Cross-candidate access | Fresh per-run workspace and no shared writable mounts |
| Arbitrary command execution on API | Server-side command allowlist; separate runner |
| Runner abuse | Internal authentication, rate limits, bounded job payload |

## 6. Deployment gate

Do not enable public candidate execution until all of these are verified on the target host:
- The platform supports the required isolation controls.
- The runner is not publicly reachable.
- No Docker socket is exposed to the runner or candidate process.
- Resource limits are effective.
- Timeout kills child processes.
- Network access is actually disabled.
- Filesystem boundaries are tested.
- A malicious-code test suite passes.

If the hosting provider cannot meet these controls, deploy the UI/API demo with execution disabled or use a dedicated secure execution provider. Do not weaken isolation merely to make the demo appear functional.

## 7. Implementation status (as built, 6 Dec 2026)

| Control | Implementation | Verified by (`services/runner/tests/`) |
|---|---|---|
| Separate service | `services/runner` container; API calls it over HTTP only | API tests use a fake runner; no exec/eval in API |
| Internal auth | HMAC-SHA256 over timestamp+method+path+body hash, 60 s window | `test_auth_and_http.py` |
| Command allowlist | Runner resolves argv from its own `task.json` copy; client sends mode + optional test file | `test_unknown_task_and_mode_are_rejected`, `test_test_target_must_match_glob` |
| Non-root, per-slot UID | `jail.py` drops to UID 20000+slot before exec | `test_runs_as_unprivileged_slot_user` |
| no_new_privs + seccomp | BPF filter: only `AF_UNIX` sockets; blocks unshare/setns/clone-NS, ptrace, mount, bpf, io_uring, keyrings, modules | `test_network_is_blocked`, `test_namespaces_and_ptrace_are_blocked` |
| Time limits | Wall clock + RLIMIT_CPU; `reaper.py` runs as the slot UID and `kill(-1)`s every process of it (no CAP_KILL needed); `tini` reaps zombies | `test_infinite_loop_*`, `test_sleeping_*`, `test_orphaned_background_processes_are_killed` |
| Memory / processes / files | RLIMIT_AS, RLIMIT_NPROC, RLIMIT_FSIZE, RLIMIT_NOFILE, RLIMIT_CORE=0 | `test_memory_bomb_is_stopped`, `test_fork_bomb_is_contained`, `test_large_file_write_is_stopped` |
| Output caps | stdout/stderr to root-owned files, read back capped at 64 KB | `test_output_flood_is_truncated` |
| Secrets | Scrubbed env; supervisor environ unreadable across UIDs | `test_environment_is_scrubbed`, `test_cannot_read_supervisor_secrets_via_proc` |
| Cross-job isolation | 0700 job dirs per slot UID, 0711 parents; the reaper deletes the slot UID's files in /tmp, /var/tmp, /dev/shm, /run/lock after every job | `test_concurrent_jobs_are_isolated_from_each_other`, `test_cannot_list_other_jobs_or_results`, `test_files_left_in_shared_dirs_do_not_leak_to_the_next_job`, `test_undeletable_directories_are_still_cleaned_up` |
| Path validation | Same rules in API (`services/paths.py`) and runner | `test_path_traversal_is_rejected` + API tests |
| Container hardening (Compose) | read-only FS, tmpfs, cap_drop ALL + 6, no-new-privileges, pids/mem/cpu limits, internal network | the whole suite runs under this profile (`runner-tests`) |
| Grading integrity | Canonical tests/config overlay, candidate pytest config stripped, hidden tests added | API `test_grading_files_drop_candidate_config_and_fake_hidden_tests` |

Residual risks: shared kernel (production path: gVisor/Firecracker); on Render's free tier the runner has a public
URL (ADR-007) and Render's network can't be locked down, so network denial relies on seccomp there; tmpfs
exhaustion by one job can briefly affect others on the same instance (bounded by the per-job timeout).
