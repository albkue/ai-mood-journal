# Handoff

**From:** Implementation loop (Phases 3.7 → 7) **To:** User review / push / staging deploy, then Phase 8 (Go backend rewrite)

- **Branch stack (local only):** `phase3/service-transactions` -> `phase3/coverage` -> `phase4/ml-extraction` -> `phase5/data-hardening` -> `phase6/coolify-deploy` -> `phase7/flutter-client` (HEAD).
- **Verified test suites (162 total, all passing):**
  - Backend: 140/140 passed, **92.36% coverage** (`--cov-fail-under=80` enforced in CI) via `backend/fastapi_server/.venv` against `db-test`.
  - ML service: 6/6 passed (`ml_service/tests/test_ml_service.py`).
  - ML core: 11/11 passed (`ml/tests`).
  - Flutter: 5/5 passed (`frontend/flutter_app/test/api_error_and_models_test.dart`).
- **What shipped across Phases 3.7 → 7:**
  - 3.7: Enforced >= 80% coverage gate in CI.
  - 4: Stateless `ml_service`, `MLClient` (`HttpMLClient` + `InProcessMLClient`), Postgres `SKIP LOCKED` worker (`app.analysis.worker`), `0002_analysis_queue` migration, slim backend Dockerfile (no torch).
  - 5: Reversible `0003_data_hardening` migration (`NOT NULL`, `ON DELETE CASCADE`, `(user_id, created_at)` index, `TIMESTAMPTZ`, `JSONB`, `refresh_tokens`), refresh-token `jti` revocation.
  - 6: `/ready` DB probe, trusted-proxy `X-Forwarded-For` rate limiting, `deploy/docker-compose.prod.yml` & `dev.yml`, `deploy/smoke.sh`, `docs/DEPLOY_COOLIFY.md`.
  - 7: Flutter `--dart-define=API_BASE_URL`, typed `ApiError` envelope parsing, `/insights/*` migration, Flutter unit tests & CI job.
- **Human-gated items still open:**
  - Push branches to run GitHub CI; deploy to Coolify staging and run `deploy/smoke.sh`.
  - Task 0.5 JWT secret rotation on prod.
  - Existing pre-Alembic DBs: run `alembic stamp 0001_baseline` once before `alembic upgrade head`.
  - Untracked: `ml/lda_presentation.html` (left untouched).
- **Next:** User sign-off on Phases 3–7, then Phase 8 (Go backend rewrite per ADR-003).
