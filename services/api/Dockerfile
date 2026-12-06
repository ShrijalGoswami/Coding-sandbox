# syntax=docker/dockerfile:1
# Build context: repository root. The API orchestrates; it never executes candidate code.
FROM python:3.11-slim
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1
WORKDIR /app

COPY services/api/requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt && rm /tmp/requirements.txt

RUN useradd --system --uid 10001 --home /nonexistent --shell /usr/sbin/nologin api

COPY services/api/app /app/app
COPY services/api/migrations /app/migrations
COPY services/api/alembic.ini /app/alembic.ini
# Task definitions: starters + hidden tests are needed for workspaces and grading.
# solution/ and EVALUATOR_NOTES.md are excluded; they are never served.
COPY tasks /app/tasks
RUN rm -rf /app/tasks/*/solution /app/tasks/*/EVALUATOR_NOTES.md /app/tasks/requirements.txt \
    && python -m compileall -q /app/app

ENV TASKS_DIR=/app/tasks \
    PORT=8000
USER api
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s CMD python -c "import urllib.request,os; urllib.request.urlopen(f'http://127.0.0.1:{os.environ[\"PORT\"]}/health', timeout=4)"
CMD ["sh", "-c", "alembic upgrade head && exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT} --proxy-headers --forwarded-allow-ips='*' --no-access-log"]
