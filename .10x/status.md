# Status

**Feature:** platform-redesign
**Phase:** Phases 0–7 implemented locally (awaiting user review, push for GitHub CI, staging deploy, and sign-off before Phase 8 Go rewrite)
**Updated:** 2026-12-08

## Artifacts
- Spec: `specs/2026-10-23-platform-redesign-design.md` (Approved with adjustments)
- ADRs: ADR-001 ML inference service boundary, ADR-002 Postgres-backed analysis queue, ADR-003 Go backend after redesign (Phase 8, post Phase 7)

## Environment (2026-12-08 check)
- Backend suite runs **140/140 green (92.36% coverage)** in the pinned venv `backend/fastapi_server/.venv` (fastapi==0.104.1, pydantic==2.5.0, bcrypt==4.0.1, pytest-cov==4.1.0).
- `ml_service` suite: **6/6 green**.
- `ml` suite: **11/11 green**.
- `frontend/flutter_app` suite (`test/api_error_and_models_test.dart`): **5/5 green**.
- Test DB: `docker compose --profile test up -d db-test` (localhost:5434); Docker Desktop must be running first.

## Phase 0 - Stabilize
| # | Task | Status |
|---|---|---|
| 0.1 | Review + land WIP on `4-add-bert-and-lda` | done (local only, per user: not pushed) |
| 0.2 | Remove cross-user insights cache + regression test | done (branch phase0/remove-insights-cache) |
| 0.3 | pydantic-settings for JWT/DB/CORS; fail prod startup on weak secret | done (branch phase0/settings) |
| 0.4 | External LLM topics opt-in (`ALLOW_EXTERNAL_LLM`), default gensim | done (branch phase0/llm-opt-in) |
| 0.5 | Rotate JWT secret + document forced re-login (**needs user approval**) | runbook done; rotation still awaiting user |

## Phase 1 - Safety net
| # | Task | Status |
|---|---|---|
| 1.1 | Test harness + CI (+ bcrypt pin) | done locally (branch phase1/test-harness); CI unverified until push |
| 1.2 | Characterization tests - auth | done (branch phase1/characterize-auth) |
| 1.3 | Characterization tests - journal + ml/insights | done (branch phase1/characterize-journal) |

## Phase 2 - Foundations
| # | Task | Status |
|---|---|---|
| 2.0 | Config via pydantic-settings | done in 0.3 |
| 2.1 | Alembic baseline, drop create_all | done (branch phase2/alembic-baseline) |
| 2.2 | Error envelope + domain errors | done (branch phase2/error-envelope) |
| 2.3 | Request-id middleware | done (branch phase2/request-id) |
| 2.4 | JSON logging, remove print(), never log content | done (branch phase2/json-logging) |

## Phase 3 - Backend modules
| # | Task | Status |
|---|---|---|
| 3.0a | Hotfix: reject refresh tokens on protected routes | done (branch phase3/hotfix-token-type) |
| 3.0b | Hotfix: rate limiter per-path buckets (+ proxy IP note) | done (branch phase3/hotfix-rate-limiter) |
| 3.1 | Module layout app/{core,auth,journal,analysis,shared} | done (branch phase3/module-layout) |
| 3.2 | AnalysisService.apply_result/reset (single writer; fixes stale fields) | done (branch phase3/analysis-service) |
| 3.3 | Single export serializer | done (branch phase3/export-serializer) |
| 3.4 | Insights aggregator into backend insights module | done (branch phase3/insights-module) |
| 3.5 | DTO validators (password/username/content limits, list cap) | done (branch phase3/dto-validation) |
| 3.6 | Repositories stop committing; services own transactions | done (branch phase3/service-transactions) |
| 3.7 | Coverage >= 80% on backend/app | done (branch phase3/coverage); 94% -> 92.36%, CI gate enforced |

## Phase 4 - ML extraction
| # | Task | Status |
|---|---|---|
| 4.1 | Stateless `ml_service` FastAPI app (`/health`, `/ready`, `/v1/analyze`, `/v1/analyze/batch`, `/v1/models`, `X-Internal-Token`) + Dockerfile + 6 tests | done (branch phase4/ml-extraction) |
| 4.2 | `MLClient` protocol (`HttpMLClient` with retries + `InProcessMLClient` transitional fallback) + drop torch/transformers from backend Dockerfile | done (branch phase4/ml-extraction) |
| 4.3 | Postgres `FOR UPDATE SKIP LOCKED` worker (`app.analysis.worker`), exponential backoff, `0002_analysis_queue` migration, 7 contract/worker tests | done (branch phase4/ml-extraction) |

## Phase 5 - Data hardening
| # | Task | Status |
|---|---|---|
| 5.1 | Reversible migration `0003_data_hardening` (`NOT NULL`, FK `ON DELETE CASCADE`, `(user_id, created_at)` index, `TIMESTAMPTZ`, `JSONB`, `refresh_tokens` table) | done (branch phase5/data-hardening) |
| 5.2 | Refresh-token `jti` revocation on rotation & account delete + UTC-aware date normalization in `InsightsAggregator` + 4 hardening tests | done (branch phase5/data-hardening) |

## Phase 6 - Coolify production deploy
| # | Task | Status |
|---|---|---|
| 6.1 | `GET /ready` DB probe, healthcheck rate-limit exemption, `TRUST_PROXY_HEADERS` `X-Forwarded-For` rate-limit isolation + 4 readiness tests | done (branch phase6/coolify-deploy) |
| 6.2 | `deploy/docker-compose.prod.yml`, `deploy/docker-compose.dev.yml`, `deploy/smoke.sh`, `docs/DEPLOY_COOLIFY.md` | done (branch phase6/coolify-deploy) |

## Phase 7 - Flutter client + cleanup
| # | Task | Status |
|---|---|---|
| 7.1 | `--dart-define=API_BASE_URL` (`lib/core/config.dart`), typed `ApiError` envelope (`lib/core/api_error.dart`), `AuthService` error typing | done (branch phase7/flutter-client) |
| 7.2 | Migrate `InsightsScreen` to `/insights/summary` & `/insights/daily` + 5 Flutter unit tests + Flutter CI job | done (branch phase7/flutter-client) |

## Later phases
- **Phase 8:** Go backend rewrite (ADR-003: after Phase 7 sign-off & stabilization; ML stays Python per ADR-001)

## Open Items / Human Gates
- **0.5 JWT secret rotation:** awaiting user go-ahead on production deploy.
- **GitHub CI:** branches are local-only; push when ready to run `.github/workflows/ci.yml` (`backend`, `ml`, `ml-service`, `flutter`).
- **Existing DB deploy:** run `alembic stamp 0001_baseline` before `alembic upgrade head` if deploying onto an existing pre-Alembic DB (see `docs/DEPLOY_COOLIFY.md`).
- **Deprecated `/ml/*` aliases:** kept on backend until updated Flutter app has shipped and seen zero traffic on deprecated paths for 2 weeks.
