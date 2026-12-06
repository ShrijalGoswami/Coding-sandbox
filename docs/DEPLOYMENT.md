# Deployment Plan

## 0. Chosen topology (free resources only, ADR-007)

| Component | Host | Plan | Notes |
|---|---|---|---|
| Web (Next.js) | Vercel | Hobby (free) | root directory `apps/web`; env `NEXT_PUBLIC_API_BASE_URL` |
| API (FastAPI) | Render web service (Docker) | Free | sleeps after 15 min idle, ~1 min wake-up |
| Runner | Render web service (Docker) | Free | public URL, HMAC-signed requests only; 1 job slot (512 MB, 0.1 CPU) |
| Database | Render Postgres | Free | 1 GB, expires 30 days after creation |

Locally (`docker compose`) the runner has no published port and sits on an internal network without internet access.

## Step by step (free tier)

1. Push the repository to GitHub.
2. Render → **New → Blueprint** → select the repo. `render.yaml` creates `sde-sandbox-runner`, `sde-sandbox-api` and `sde-sandbox-db`. Leave `RUNNER_URL` and `CORS_ORIGINS` empty for now, then apply.
3. When the runner is live, open `https://<runner>.onrender.com/health`. It must report `"status": "ok"` with `uid_drop`, `seccomp`, `network_blocked` and `namespaces_blocked` all `true`.
4. On `sde-sandbox-api` set `RUNNER_URL=https://<runner>.onrender.com` and save; it redeploys and runs migrations.
5. Vercel → **Add New Project** → import the repo, root directory `apps/web`, env `NEXT_PUBLIC_API_BASE_URL=https://<api>.onrender.com` → Deploy.
6. On `sde-sandbox-api` set `CORS_ORIGINS=https://<project>.vercel.app` (preview URLs matching `CORS_ORIGIN_REGEX` already work).
7. Smoke test: `python scripts/e2e_smoke.py --api https://<api>.onrender.com --admin-token <ADMIN_TOKEN from Render>`.

### As deployed (6 Dec 2026)

- **Vercel** project `coding-sandbox` is connected to the GitHub repo: every push to `main` deploys production. Project settings must be **Root Directory `apps/web`** and **Framework `Next.js`**. With the defaults (repo root, no framework) a push produced an empty deployment that 404'd every route; fixed by setting both, and rolled back with `vercel promote <last good deployment>`.
- **Render** Blueprint `coding-sandbox` deploys from the public repo URL (no GitHub app connected), so redeploy with **Manual Deploy → Deploy latest commit** on `sde-sandbox-runner` first, then `sde-sandbox-api`.

## 1. Deployment topology

Recommended split:
- Next.js frontend: Vercel.
- FastAPI API: Render or another container host.
- Runner: private service on infrastructure that supports hardened process/container isolation.
- PostgreSQL: managed database.

The assignment allows Vercel or Render. If frontend is on Vercel, the FastAPI backend and execution service must be deployed separately.

## 2. Environment configuration

Frontend:
```env
NEXT_PUBLIC_API_BASE_URL=https://<api-domain>
```

API:
```env
APP_ENV=production
DATABASE_URL=<managed-postgres-url>
CORS_ORIGINS=https://<frontend-domain>
RUNNER_INTERNAL_URL=http://<private-runner-host>
RUNNER_SHARED_SECRET=<secret-manager-value>
MAX_WORKSPACE_BYTES=1048576
MAX_FILE_BYTES=262144
RUN_TIMEOUT_SECONDS=8
MAX_OUTPUT_BYTES=65536
```

Runner:
- Internal authentication secret.
- Strict job limits.
- No public ingress.
- No candidate secrets.
- No network egress for candidate processes.

Never commit real secrets. Use host secret management.

## 3. Deployment sequence

1. Provision PostgreSQL and apply migrations.
2. Deploy runner privately and verify isolation controls.
3. Deploy FastAPI with private runner connectivity.
4. Configure CORS and API health checks.
5. Deploy Next.js and set API base URL.
6. Run smoke tests against the deployed system.
7. Verify one passing task, one failing task, timeout behavior, save/restore, and submission.

## 4. Platform capability gate

Before choosing a runner host, verify it supports:
- Non-root execution.
- CPU/memory/PID limits.
- Process termination.
- Network isolation.
- Filesystem isolation.
- Private service-to-service communication.

If not, do not run arbitrary candidate code on that platform. Use a dedicated sandbox provider or disable execution in the public deployment until secure infrastructure is available.

## 5. Production checklist

- [ ] HTTPS enabled.
- [ ] Correct CORS allowlist.
- [ ] Database backups configured.
- [ ] API rate limits configured.
- [ ] Runner has no public ingress.
- [ ] Candidate network egress disabled.
- [ ] Resource limits verified.
- [ ] Logs avoid secrets and unnecessary source-code capture.
- [ ] Workspace/session retention policy defined.
- [ ] Health checks and error monitoring configured.
- [ ] Public README contains verified URLs only.
