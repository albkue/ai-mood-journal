# Coolify Production Deployment Runbook (Phase 6)

## Architecture
`deploy/docker-compose.prod.yml` runs five services on one Coolify server:
- `db` — PostgreSQL 16 (internal network only, no published ports)
- `migrate` — one-shot container running `alembic upgrade head` before `api` and `worker` start
- `ml-service` — stateless FastAPI inference service (internal network only, no Traefik labels, `X-Internal-Token` required)
- `api` — slim FastAPI server (no `torch`/`transformers`), behind Traefik with `/ready` healthcheck and `TRUST_PROXY_HEADERS=true`
- `worker` — same image as `api`, running `python -m app.analysis.worker` (`FOR UPDATE SKIP LOCKED`)

## Required Coolify Environment Secrets
Set all of these in Coolify (never commit them):
- `DB_USER` — Postgres username
- `DB_PASSWORD` — strong random Postgres password
- `DB_NAME` — `mood_journal`
- `SECRET_KEY` — >= 32 random bytes (`openssl rand -hex 32`); `api` refuses to start in `ENV=prod` with a default/short secret
- `ML_INTERNAL_TOKEN` — >= 16 random bytes (`openssl rand -hex 24`) shared between `api`/`worker` and `ml-service`
- `CORS_ORIGINS` — comma-separated production origins (e.g. `https://app.example.com`)

## First Deploy Against an Existing Database
If the database was previously created by `Base.metadata.create_all()` before Alembic was adopted:
1. Take a manual Postgres backup first.
2. Run once before the first `migrate` run:
   ```bash
   docker compose -f deploy/docker-compose.prod.yml run --rm migrate alembic stamp 0001_baseline
   ```
3. Then let `migrate` apply `0002_analysis_queue` and `0003_data_hardening` via `alembic upgrade head`.

Fresh databases need no stamping — `migrate` runs `alembic upgrade head` automatically.

## Scheduled Backups
Enable Coolify's built-in scheduled Postgres backups (daily, 14-day retention) on the `db` service before running Phase 5+ schema changes in production.

## Post-Deploy Verification
1. Run `BASE_URL=https://<your-api-domain> ./deploy/smoke.sh`.
2. Confirm `ml-service` is **not** reachable from the public internet.

## Rollback Procedure
- **App / Worker rollback:** redeploy the previous image tag in Coolify.
- **ML model rollback:** roll back only the `ml-service` image tag; re-queue affected rows (`UPDATE journal_entries SET analysis_status='pending', analysis_attempts=0 WHERE analysis_model_version='<bad>'`).
- **Schema rollback:** every migration ships with `downgrade()` (`alembic downgrade <target_rev>`).
