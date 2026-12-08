# Status

**Feature:** platform-redesign
**Phase:** Phase 0 signed off (2026-10-23) -> Phase 1 done; gate WAIVED by user 2026-10-23 (CI not yet run on GitHub) -> Phase 2 signed off by user 2026-10-24 (CI/staging waived) -> Phase 3 (Backend modules) in progress
**Updated:** 2026-11-04

## Artifacts
- Spec: `specs/2026-10-23-platform-redesign-design.md` (Approved with adjustments)
- ADRs: ADR-001 ML inference service boundary, ADR-002 Postgres-backed analysis queue, ADR-003 Go backend after redesign (Phase 8, post Phase 7)

## Environment (2026-11-04 check)
- Backend suite runs 125/125 green in the pinned venv `backend/fastapi_server/.venv` (fastapi==0.104.1, pydantic==2.5.0, bcrypt==4.0.1). Use this venv, not global Python — global env has drifted (fastapi 0.141.1, pydantic 2.12) and 2 tests fail there only due to FastAPI's 401-not-403 behavior change for missing bearer tokens.
- Test DB: `docker compose --profile test up -d db-test` (localhost:5434); Docker Desktop must be running first.

## Phase 0 - Stabilize
| # | Task | Status |
|---|---|---|
| 0.1 | Review + land WIP on `4-add-bert-and-lda` | done (local only, per user: not pushed) |
| 0.2 | Remove cross-user insights cache + regression test | done (branch phase0/remove-insights-cache) |
| 0.3 | pydantic-settings for JWT/DB/CORS; fail prod startup on weak secret | done (branch phase0/settings) |
| 0.4 | External LLM topics opt-in (`ALLOW_EXTERNAL_LLM`), default gensim | done (branch phase0/llm-opt-in) |
| 0.5 | Rotate JWT secret + document forced re-login (**needs user approval**) | runbook done; rotation still awaiting user (carried open past Phase 0 sign-off) |

## Phase 1 - Safety net
| # | Task | Status |
|---|---|---|
| 1.1 | Test harness + CI (+ bcrypt pin) | done locally (branch phase1/test-harness); CI unverified: branch not pushed |
| 1.2 | Characterization tests - auth | done (branch phase1/characterize-auth), 24 tests |
| 1.3 | Characterization tests - journal + ml/insights | done (branch phase1/characterize-journal), 34 tests; suite 68 passed x3 |

## Phase 2 - Foundations
| # | Task | Status |
|---|---|---|
| 2.0 | Config via pydantic-settings | done in 0.3 |
| 2.1 | Alembic baseline, drop create_all | done (branch phase2/alembic-baseline) |
| 2.2 | Error envelope + domain errors | done (branch phase2/error-envelope); 72 tests |
| 2.3 | Request-id middleware | done (branch phase2/request-id); 78 tests |
| 2.4 | JSON logging, remove print(), never log content | done (branch phase2/json-logging); 86 tests incl. review fix |

## Phase 3 - Backend modules
| # | Task | Status |
|---|---|---|
| 3.0a | Hotfix: reject refresh tokens on protected routes | done (branch phase3/hotfix-token-type) |
| 3.0b | Hotfix: rate limiter per-path buckets (+ proxy IP note) | done (branch phase3/hotfix-rate-limiter); 89 tests |
| 3.1 | Module layout app/{core,auth,journal,analysis,shared} | done (branch phase3/module-layout) |
| 3.2 | AnalysisService.apply_result/reset (single writer; fixes stale fields) | done (branch phase3/analysis-service); 91 tests |
| 3.3 | Single export serializer | done (branch phase3/export-serializer); 93 tests |
| 3.4 | Insights aggregator into backend insights module | done (branch phase3/insights-module); 105 backend + 11 ML tests |
| 3.5 | DTO validators (password/username/content limits, list cap) | done (branch phase3/dto-validation); 117 tests |
| 3.6 | Repositories stop committing; services own transactions | done (branch phase3/service-transactions); 125 tests |
| 3.7 | Coverage >= 80% on backend/app | done (branch phase3/coverage); 94% coverage, 125 tests, CI gate enforced |

## Phase gates (all required before next phase)
CI green, characterization tests green, staging deploy, smoke test, user sign-off.

## Later phases
1 Safety net, 2 Foundations, 3 Backend modules, 4 ML extraction, 5 Data hardening, 6 Coolify prod, 7 Flutter + cleanup, 8 Go backend rewrite (user decision 2026-11-04, ADR-003: after Phase 7; ML stays Python per ADR-001)

## Blockers
- Phase 0 gate (user decision 2026-10-23): local tests green + user review. Full gate from Phase 1.
- Branches stay local (user decision); Phase 0 tasks are stacked branches.
- Phase 1 gate needs CI green, but branches are local only: CI cannot run until something is pushed. Ask user before the gate.
- DEPLOY BLOCKER: from 2.1 on, the app no longer creates tables. Before deploying to any existing DB: `alembic stamp 0001_baseline` (user approval). Fresh DBs need `alembic upgrade head` as a pre-deploy step (Phase 6).
