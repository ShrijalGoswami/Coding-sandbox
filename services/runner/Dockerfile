# syntax=docker/dockerfile:1
# Build context: repository root.

# --- Stage 1: keep only task.json manifests (never ship starters, solutions or hidden tests to the runner)
FROM python:3.11-slim AS manifests
COPY tasks /src/tasks
RUN set -eux; mkdir -p /out; \
    for d in /src/tasks/*/; do \
      id="$(basename "$d")"; \
      if [ -f "$d/task.json" ]; then mkdir -p "/out/$id" && cp "$d/task.json" "/out/$id/"; fi; \
    done

# --- Stage 2: shared base (deps, users, code)
FROM python:3.11-slim AS base
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1
WORKDIR /app

# tini runs as PID 1 and reaps orphaned job processes. Without it, killed orphans stay as zombies
# that still count against the slot user's process limit and break the next job.
RUN apt-get update \
    && apt-get install -y --no-install-recommends tini \
    && rm -rf /var/lib/apt/lists/*
ENTRYPOINT ["/usr/bin/tini", "--"]

# Runner server deps + the libraries candidate code may import (pytest, fastapi, httpx).
COPY services/runner/requirements.txt /tmp/runner-requirements.txt
COPY tasks/requirements.txt /tmp/task-requirements.txt
RUN pip install --no-cache-dir -r /tmp/runner-requirements.txt -r /tmp/task-requirements.txt \
    && rm -f /tmp/*-requirements.txt

# One unprivileged user per concurrency slot (uid/gid 20000-20007). Jobs never run as root.
RUN set -eux; for i in $(seq 0 7); do \
      uid=$((20000 + i)); \
      groupadd -g "$uid" "sandbox$i"; \
      useradd -u "$uid" -g "$uid" -M -d /nonexistent -s /usr/sbin/nologin "sandbox$i"; \
    done

COPY --from=manifests /out /app/tasks
COPY services/runner/runner /app/runner
RUN mkdir -p /sandbox && chmod 0711 /sandbox && python -m compileall -q /app/runner

ENV RUNNER_TASKS_DIR=/app/tasks \
    RUNNER_SANDBOX_ROOT=/sandbox \
    PORT=8080

# --- Stage 3: hostile-code test suite (docker compose --profile test run --rm runner-tests)
FROM base AS test
COPY services/runner/tests /app/tests
CMD ["python", "-m", "pytest", "-q", "-p", "no:cacheprovider", "/app/tests"]

# --- Stage 4: runtime. Must stay the LAST stage: hosts like Render build the final stage by default.
FROM base AS runtime
EXPOSE 8080
# The supervisor runs as root *inside the container* only so it can drop each job to its slot UID
# (setuid/setgid/chown). Candidate code never runs as root (runner/jail.py), and cleanup runs as the
# slot user (runner/reaper.py), so no CAP_KILL / CAP_DAC_OVERRIDE / CAP_FOWNER is needed.
CMD ["sh", "-c", "exec uvicorn runner.main:app --host 0.0.0.0 --port ${PORT} --no-access-log"]
