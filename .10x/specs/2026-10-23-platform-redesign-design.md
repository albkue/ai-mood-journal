# Mood Journal — Platform Redesign (Design Spec)

**Status:** Approved with adjustments (2026-10-23) — see "Approval adjustments" at end
**Date:** 2026-10-23
**Feature slug:** `platform-redesign`
**Scope:** Incremental (strangler) refactor of Flutter + FastAPI + PostgreSQL + ML pipeline. No full rewrite. Deploy target stays Coolify.

---

## 1. Executive assessment

The product works end to end (register → write entry → background ML analysis → insights), and parts of a layered design already exist (`repositories/`, `services/`). The problems are not "wrong framework"; they are **missing boundaries, one live data-leak bug, dev-only deployment config, and zero backend tests**. All are fixable incrementally.

### Ranked problems (severity × likelihood)

| # | Problem | Evidence | Impact |
|---|---|---|---|
| 1 | **Cross-user insights leak via cache** | `ml/services/insights_aggregator.py:73,156,224,310,389,471` — cache keys are `trends_{days}_{len(entries)}` etc. with no `user_id`. A process-wide singleton serves user A's cached insights to user B when entry counts match. `invalidate_cache(user_id)` deletes by prefix `str(user_id)`, which matches no key, so invalidation is a no-op. | Privacy breach of mental-health data. Fix first. |
| 2 | **Hard-coded JWT secret** | `backend/fastapi_server/app/auth.py:11` — `SECRET_KEY = "your-secret-key-change-this-in-production"`; the `SECRET_KEY` env var in compose is never read. | Anyone can forge tokens for any user. |
| 3 | **Journal text sent to third-party LLM** | `ml/.env.example` sets `TOPIC_MODELER_TYPE=llm` (Gemini/OpenAI). | Private journal content leaves the system without user consent. |
| 4 | **ML runs inside the API process** | `routers/ml.py:12-29` `sys.path` hacks; models load at import (`get_insights_service()` at module level); `torch`+`transformers` in backend requirements; `BackgroundTasks` run inference in the API worker; `/ml/entries/analyze-all` runs inference for every pending entry synchronously in one request. | Multi-GB image, slow cold start, API latency spikes, analysis lost on restart, no independent scaling or rollback. |
| 5 | **Duplicated business logic** | "Run analysis → `update_analysis(...)` with 6 fields" copied 3× (`journal.py:run_ml_analysis`, `ml.py:analyze_entry`, `ml.py:analyze_all_entries`). Two insights implementations (`JournalService.get_insights` vs `/ml/insights`) with different trend math. Three exports (`/auth/export-data`, `/journal/entries/export/json`, `/csv`) with different field names (`sentiment_label` vs `emotion`). Entry→dict mapping duplicated. `auth.get_user` duplicates `UserRepository.get_by_username`. | Behaviour drifts; fixes land in one copy only. |
| 6 | **No schema migrations** | `main.py:11` `Base.metadata.create_all`; Alembic installed but unused. `clear_analysis` leaves `mood_category`/distributions stale. Columns nullable that shouldn't be (`email`, `content`, `user_id`). No FK `ON DELETE CASCADE`, no `(user_id, created_at)` index, naive UTC timestamps, `JSON` not `JSONB`. | Any schema change is a manual prod operation; stale/incorrect data. |
| 7 | **Inconsistent API responses** | Errors are `{"detail": str}` from mixed `ValueError`→`HTTPException` translation in routers; FastAPI 422 returns `detail` as a list (Flutter reads `['detail']` as a string); ML endpoints have no `response_model`; deletes return ad-hoc `{"message": ...}`. | Client parsing bugs, no stable error codes, untyped OpenAPI. |
| 8 | **Weak testing** | `tests/` empty; backend has no tests; Flutter has only the default `widget_test.dart`; `ml/tests` exist but are not run in CI; no CI. | Every refactor step is unverified. |
| 9 | **Dev-only deployment** | `docker-compose.yml`: `--reload`, source bind-mounts, `postgres/postgres` creds, DB port published, no backend healthcheck. CORS hard-coded to localhost. Flutter `baseUrl` hard-coded to `10.0.2.2`. In-memory rate limiter keyed on `request.client.host` — behind Coolify's Traefik every request has the proxy IP, so **login is limited to 5/min for all users combined**; per-process state is also wrong with >1 worker and the dict never shrinks. | Outages and lockouts once deployed; secrets in repo. |
| 10 | **Messy layout** | `ml/` mixes research (notebooks, CSVs, `.h5`, zip, a venv at `ml/ml/`) with runtime code; runtime package is imported as top-level `services` (name collision risk with backend `app.services`). Insights aggregation (pure statistics, business logic) lives in `ml/`. | Hard to package, hard to own. |

Lower priority (track, don't lead with): stateless refresh tokens with no revocation (rotation issues a new token but the old one stays valid 7 days); JWT `sub` is username (rename = token confusion); `print()` instead of logging; sanitizer strips `<...>` from journal text (may eat legitimate content like "I <3 this"); `version: '3.8'` compose key obsolete.

### Verdict
Keep the stack. Do a **modular monolith backend + separate stateless ML inference service**, migrated in small PRs behind characterization tests. Estimated 4–6 weeks part-time; first two weeks are safety (hotfixes, tests, migrations) with no visible feature change.

---

## 2. Approaches considered (ML boundary is the key decision)

| Option | Summary | Pros | Cons | Verdict |
|---|---|---|---|---|
| **A. ML as separate inference service + DB-backed job queue** | New `ml-service` container (FastAPI, stateless, `POST /v1/analyze`). Backend owns entries, status, insights. A backend worker process polls `pending` entries (`FOR UPDATE SKIP LOCKED`) and calls ML over the internal network. | Backend image drops torch (~2–3 GB → ~200 MB); ML scales/redeploys independently; analysis survives restarts; clear contract; no new infra (Postgres is the queue). | One extra container; network hop; need a contract test. | **Recommended** |
| B. ML as an in-process Python package | Make `ml/` an installable package, import it cleanly, keep BackgroundTasks. | Smallest change. | Keeps every problem in #4 except the `sys.path` hack. | Use only as the transitional mode (`ML_MODE=inprocess`) during cutover. |
| C. Celery/RQ + Redis | Classic task queue. | Mature retries, scheduling. | New infra to run and monitor on Coolify for a workload of a few jobs/minute. | Not now (YAGNI). Revisit if > ~50 jobs/s. |
| D. Full rewrite | — | — | High risk, explicitly ruled out. | Rejected. |

---

## 3. Target architecture

```
┌──────────────┐  HTTPS   ┌────────────────────── Coolify (one server) ──────────────────────┐
│ Flutter app  │────────▶ │ Traefik ─▶ api (FastAPI, uvicorn N workers)                       │
└──────────────┘          │              │  modules: auth · journal · insights · analysis     │
                          │              ▼                                                    │
                          │           Postgres 16  ◀────  worker (same image as api,          │
                          │              ▲                 `python -m app.analysis.worker`)   │
                          │              │                       │ internal HTTP + token      │
                          │              └───────────────────────┼──────────────────────┐     │
                          │                                      ▼                      │     │
                          │                         ml-service (FastAPI, stateless)     │     │
                          │                         emotion + topic inference only      │     │
                          └──────────────────────────────────────────────────────────────────┘
```

### Responsibilities (the boundary rule)

| Unit | Owns | Must not |
|---|---|---|
| **api** | HTTP contract, auth, validation, entries CRUD, exports, insights aggregation, error envelope | import torch/transformers/gensim; call ML synchronously on write paths |
| **worker** | Pick pending entries, call ML client, persist result, retries/backoff, `model_version` stamping | serve HTTP |
| **ml-service** | Load models once, `text → emotion/topic/mood_score`, report model versions, readiness | touch the DB, know about users, call external LLMs unless `ALLOW_EXTERNAL_LLM=true` |
| **Postgres** | Source of truth, job queue (`analysis_status`), refresh-token revocation | — |
| **Flutter** | UI, typed API client, token storage, error-code mapping | business rules (mood categorisation etc.) |

Decision: **insights aggregation moves from `ml/` into backend `insights` module** — it is deterministic statistics over DB rows, not inference. ML stays pure inference.

### Data flow — create entry
1. `POST /api/v1/journal/entries` → validate → insert with `analysis_status='pending'` → 201 (no ML call).
2. Worker loop (every 2 s): `SELECT … WHERE analysis_status='pending' AND next_attempt_at <= now() ORDER BY id LIMIT 10 FOR UPDATE SKIP LOCKED`.
3. Worker → `POST ml-service/v1/analyze/batch`.
4. Success → `AnalysisService.apply_result()` writes all analysis columns + `analysis_model_version`, status `analyzed`. Failure → `analysis_attempts += 1`, exponential `next_attempt_at`; after 5 attempts → `failed` with `analysis_error`.
5. Client polls entry (existing behaviour) or the list shows `pending` badge (existing).

### Failure modes
| Failure | Behaviour |
|---|---|
| ml-service down | Entries stay `pending`; writes unaffected; `/ready` on api still OK; alert on pending age > 10 min. |
| Worker crash mid-batch | Row locks released on connection drop; rows stay `pending`; retried. |
| Bad model deploy | Roll back ml-service image tag in Coolify; re-queue entries with `analysis_model_version = bad` via admin script. |
| DB down | api `/ready` fails → Traefik stops routing; worker backs off. |

---

## 4. Folder structure (target)

```
mood_journal/
├── backend/                          # was backend/fastapi_server (renamed in Phase 3)
│   ├── app/
│   │   ├── main.py                   # create_app(): middleware, routers, exception handlers
│   │   ├── core/
│   │   │   ├── config.py             # pydantic-settings Settings (single source of env)
│   │   │   ├── db.py                 # engine, SessionLocal, get_db
│   │   │   ├── security.py           # hashing, JWT encode/decode, get_current_user
│   │   │   ├── errors.py             # AppError hierarchy + handlers
│   │   │   └── logging.py            # JSON logs + request-id middleware
│   │   ├── auth/                     # router.py schemas.py service.py repository.py models.py
│   │   ├── journal/                  # router.py schemas.py service.py repository.py models.py export.py
│   │   ├── insights/                 # router.py schemas.py service.py aggregator.py (moved from ml/)
│   │   ├── analysis/                 # client.py (ML HTTP + in-process adapter) service.py worker.py
│   │   └── shared/                   # sanitization.py, pagination.py
│   ├── migrations/                   # Alembic
│   ├── tests/
│   │   ├── conftest.py               # Postgres test DB, client, fake ML client, user factory
│   │   ├── unit/                     # services, aggregator, sanitization (no DB)
│   │   ├── integration/              # routers against real Postgres
│   │   └── contract/                 # ml-service contract (schema) tests
│   ├── Dockerfile                    # slim: no torch
│   └── pyproject.toml / requirements.txt
├── ml_service/
│   ├── app/
│   │   ├── main.py                   # /health, /ready, /v1/analyze, /v1/analyze/batch, /v1/models
│   │   ├── schemas.py
│   │   ├── config.py
│   │   └── inference/
│   │       ├── emotion/              # predictors split from emotion_predictor.py (bert, keyword, …)
│   │       ├── topics/               # gensim LDA, zero-shot, llm (opt-in)
│   │       ├── preprocessing.py
│   │       └── analyzer.py           # EntryAnalyzer
│   ├── tests/                        # existing ml/tests move here
│   ├── Dockerfile                    # torch CPU wheels, models baked in or volume-mounted
│   └── requirements.txt              # runtime only (no jupyter/matplotlib/seaborn)
├── ml_research/                      # was ml/: notebooks, training scripts, datasets, artifacts (not deployed)
├── frontend/flutter_app/lib/
│   ├── core/                         # api_client.dart, api_error.dart, config.dart (--dart-define)
│   ├── features/{auth,journal,insights}/{data,models,ui}/
│   └── main.dart
├── deploy/
│   ├── docker-compose.prod.yml       # Coolify: api, worker, ml-service, db (no published DB port)
│   └── docker-compose.dev.yml        # current dev setup (reload, mounts)
└── .github/workflows/ci.yml
```

Rule: a module may import `core/` and `shared/` and another module's **service** — never another module's repository or models directly.

---

## 5. API and service contracts

### 5.1 Public API (Flutter ↔ api) — backward compatible

Paths stay under `/api/v1`. Success bodies keep today's shapes so the shipped app keeps working. Changes are additive.

**Error envelope (all non-2xx):**
```json
{ "detail": "Entry not found", "code": "entry_not_found", "request_id": "01JB…", "errors": [] }
```
- `detail` stays a **string** (Flutter reads it today). `code` is a stable snake_case identifier. `errors` holds field-level validation items for 422 (`[{ "field": "content", "message": "…" }]`).
- Code catalogue (initial): `validation_error` 422, `unauthorized` 401, `token_expired` 401, `forbidden` 403, `entry_not_found` 404, `email_taken` 409, `username_taken` 409, `rate_limited` 429, `analysis_not_failed` 409, `ml_unavailable` 503, `internal_error` 500.
- Note: register duplicates move from 400 → 409. Flutter only checks `statusCode == 200`, so this is safe; listed in changelog.

**Endpoint map (current → target)**

| Current | Target | Notes |
|---|---|---|
| `POST /auth/register\|login\|refresh` | same | refresh revokes old token (jti table). |
| `GET /auth/export-data` | same, served by `journal.export` | single serializer. |
| `DELETE /auth/delete-account` | same | also revokes refresh tokens; cascade delete via FK. |
| `GET/POST/PUT/DELETE /journal/entries…` | same | list adds `X-Total-Count`; `limit` capped at 100; `DELETE` → 204 (Flutter checks? verify in Task 7; keep 200 + body if it does). |
| `GET /journal/entries/export/{json,csv}` | same | shared serializer, consistent field names (`emotion` alias kept). |
| `POST /journal/entries/{id}/retry-analysis` | same | sets `pending`, resets attempts. |
| `GET /journal/insights` | **deprecated** alias of `/insights/summary` | `Deprecation` header; removed after Flutter migrates. |
| `GET /ml/insights`, `/ml/daily-insights`, `/ml/streaks`, `/ml/time-of-day`, `/ml/weekly-patterns`, `/ml/topic-patterns` | `/insights/{summary,daily,streaks,time-of-day,weekly,topics}` | old `/ml/*` paths kept as aliases until Phase 7. All get `response_model`s. |
| `GET /ml/entries/{id}/explanation` | `/insights/entries/{id}/explanation` | alias kept. |
| `POST /ml/analyze` | same (proxied to ml-service) | `text` max 10 000 chars; 5/min per user. |
| `POST /ml/entries/{id}/analyze`, `/ml/entries/analyze-all` | re-queue only (202 Accepted) | no synchronous inference in request path. |
| — | `GET /health` (liveness), `GET /ready` (DB check) | for Coolify healthchecks. |

### 5.2 DTOs (Pydantic v2, backend)

```
UserCreate{email: EmailStr, username: str[3..50, ^[a-zA-Z0-9_.-]+$], password: str[8..128]}
UserOut{id, email, username, created_at}
TokenPair{access_token, refresh_token, token_type="bearer"}
EntryCreate{title: str[0..200]="", content: str[1..50000]}          # mood_rating dropped (unused)
EntryUpdate{title?: str[0..200], content?: str[1..50000]}            # at least one required (model_validator)
EntryOut{id, user_id, title, content, mood_score?, mood_category?, sentiment_label?, dominant_topic?,
         emotion_distribution?, topics_distribution?, analysis_status: Literal[pending,analyzed,failed],
         created_at, updated_at}
InsightsSummary{total_entries, average_mood, mood_trend, mood_volatility?, best_day?, worst_day?,
                emotions_distribution, topics_distribution, period_days}
DailyInsights / Streaks / TimeOfDay / WeeklyPatterns / TopicPatterns  # typed from current aggregator output
ErrorOut{detail: str, code: str, request_id: str, errors: list[FieldError]}
```
Sanitization moves into DTO `field_validator`s; routers stop calling `sanitize_*` directly.

### 5.3 Service and repository contracts (backend)

```
AuthService
  register(UserCreate) -> User                       raises EmailTaken | UsernameTaken
  login(username, password) -> TokenPair             raises InvalidCredentials
  refresh(refresh_token) -> TokenPair                raises InvalidToken (revokes used jti)
  delete_account(user, password, confirm) -> None    raises InvalidCredentials | ValidationError

JournalService
  create(user, EntryCreate) -> JournalEntry          (status=pending)
  list(user, skip, limit) -> (list[JournalEntry], total)
  get(user, id) -> JournalEntry                      raises EntryNotFound
  update(user, id, EntryUpdate) -> JournalEntry      (content change -> AnalysisService.reset)
  delete(user, id) -> None
  export(user, fmt: json|csv) -> bytes/stream

AnalysisService
  reset(entry) -> None                               clears ALL analysis fields, status=pending
  apply_result(entry, AnalysisResult) -> None        the ONLY writer of analysis columns
  mark_failed(entry, error) -> None
  claim_pending(batch_size) -> list[JournalEntry]    FOR UPDATE SKIP LOCKED
  analyze_text(text) -> AnalysisResult               ad-hoc, via MLClient

MLClient (Protocol)                                  two impls: HttpMLClient, InProcessMLClient (transitional)
  analyze(texts: list[str]) -> list[AnalysisResult]  raises MLUnavailable | MLBadResponse

InsightsService
  summary(user, days) / daily(user) / streaks(user, threshold) / time_of_day(user)
  / weekly(user) / topics(user) / explanation(user, entry_id)
  (no cache initially; add per-user keyed cache only if p95 > 300 ms)

Repositories: UserRepository, JournalRepository, RefreshTokenRepository
  - take a Session, never commit (service owns the transaction via `with db.begin()`)
  - always scope by user_id for user data (no unscoped get_by_id on entries)
```

Domain errors (`core/errors.py`): `AppError(code, http_status, detail)` → subclasses above. One exception handler renders `ErrorOut`. Routers contain no `try/except ValueError`.

### 5.4 ML service contract (api/worker ↔ ml-service, internal only)

```
Auth: header X-Internal-Token: <shared secret>; not exposed via Traefik.

POST /v1/analyze/batch
  req:  { "texts": [str 1..10000] (1..32 items) }
  resp: { "model_version": "emotion=bert-goemotions@1;topic=lda20@1",
          "results": [ { "emotion": "joy", "confidence": 0.91,
                         "emotion_distribution": {"joy": 0.91, …},
                         "mood_score": 0.84, "mood_category": "great",
                         "dominant_topic": "work", "topic_confidence": 0.33,
                         "topics_distribution": {"work": 0.33, …} } ] }
  errors: 422 invalid input, 503 models not ready
POST /v1/analyze           single-text convenience, same result object
GET  /v1/models            { emotion: {type, variant, version}, topic: {type, version} }
GET  /health  (process up)   GET /ready (models loaded)
Timeouts: client 10 s per batch, 2 retries on 503/connection error.
```
Contract is pinned by a JSON schema test in `backend/tests/contract/` run against both client impls.

---

## 6. Error handling, logging, testing strategy

**Error handling:** domain exceptions in services → single handler → `ErrorOut`. Unhandled exceptions → 500 `internal_error`, logged with `request_id`, no stack trace to client. ML errors never surface on write paths (async).

**Logging:** JSON lines via stdlib `logging`; fields `ts, level, request_id, user_id, path, status, duration_ms`. No journal content in logs, ever. `print()` removed.

**Testing pyramid:**
| Layer | Tool | What | Gate |
|---|---|---|---|
| Unit | pytest | aggregator stats, mood categorisation, sanitizers, services with fake repos | every PR |
| Integration | pytest + real Postgres (compose `db-test`, tmpfs) + `TestClient` | every endpoint: happy path, 401, 404 cross-user, 422 | every PR |
| Characterization | same | snapshot status + JSON shape of every current endpoint **before** refactor; must stay green through Phases 2–4 | every PR |
| Contract | pytest + jsonschema | ml-service response schema; `HttpMLClient` vs `InProcessMLClient` parity | every PR touching analysis/ml |
| ML | existing `ml/tests` | model loads, deterministic keyword predictor | nightly / ml PRs |
| Flutter | `flutter test` | API client parsing (`code`, `detail`), models `fromJson` | every PR touching frontend |
| Smoke | curl script | `/ready`, register→login→create→poll analyzed | post-deploy on Coolify |

Coverage target: 80 % lines on `backend/app` by end of Phase 3; no global target for Flutter.
Security tests mandatory: cross-user access returns 404 for every `{entry_id}` route; insights never include another user's data (regression test for problem #1).

---

## 7. Refactor roadmap (phases, hard gates)

Each phase ends with a gate: CI green, characterization suite green, deploy to Coolify staging, smoke passes, user sign-off.

| Phase | Goal | PRs (≈ ½ day each) | Gate |
|---|---|---|---|
| **0. Stabilize** | Stop the bleeding | land WIP branch; remove leaking cache; secret from env; LLM topics opt-in | leak regression test passes; prod secret rotated |
| **1. Safety net** | Make change safe | test harness + CI; characterization tests auth/journal/ml | all current endpoints snapshotted |
| **2. Foundations** | Shared plumbing | `core/config`; Alembic baseline + stamp; error envelope + request-id; JSON logging | migrations run in CI from empty DB; errors match contract |
| **3. Backend modules** | Remove duplication | move to `modules/`; `AnalysisService.apply_result`; single export serializer; aggregator into `insights/`; DTO validators; repos stop committing | characterization green; coverage ≥ 80 % |
| **4. ML extraction** | Boundary | `ml_service/` app + Dockerfile; `MLClient` with `ML_MODE=inprocess\|http`; worker with SKIP LOCKED; cut over; drop torch from api image | contract tests green; staging runs on `http` for 48 h; pending age < 1 min |
| **5. Data hardening** | Integrity | NOT NULL + cascade + indexes; timestamptz; JSONB; analysis_attempts/next_attempt_at/error/model_version; refresh-token table | migrations reversible; tested on prod snapshot |
| **6. Deploy** | Production-ready Coolify | prod compose; healthchecks; migrations as pre-deploy; trusted-proxy rate limiting; CORS from env; backups | smoke on prod; rollback rehearsed once |
| **7. Client + cleanup** | Finish | Flutter typed client + `--dart-define` base URL; migrate to `/insights/*`; remove deprecated routes after app release | no traffic on deprecated paths for 2 weeks |

Rollback per phase: every PR is revertable alone; Phase 4 rollback = set `ML_MODE=inprocess`; Phase 5 migrations ship with `downgrade()`.

---

## 8. Risks and assumptions

### Security
- Forged JWTs possible today (hard-coded secret) → rotate secret on first deploy of Phase 0; all users re-login.
- Cross-user insights leak exists today → if prod has had >1 user, treat as a reportable incident; decide on user notification.
- Third-party LLM receives journal text if `TOPIC_MODELER_TYPE=llm` → default off, explicit opt-in flag, document.
- Refresh tokens unrevocable → jti table in Phase 5.
- ML internal endpoint must not be routed publicly → no Traefik labels on ml-service; token header.
- Secrets in compose (`postgres/postgres`) → Coolify secrets only.

### Reliability
- Model load time (BERT ~440 MB download) → bake weights into ml image at build; `/ready` gates traffic.
- Memory: BERT + LDA ≈ 1.5–2 GB RAM in ml-service → confirm VPS size; 1 ml worker process.
- `BackgroundTasks` lose work on restart → replaced by DB queue in Phase 4.
- Rate limiter behind proxy → trusted `X-Forwarded-For` (Coolify/Traefik) or move limiting to Traefik middleware.

### Database
- `create_all` → Alembic: baseline must exactly match prod schema; run `alembic stamp head` on prod, never `upgrade` from zero there.
- Adding NOT NULL to existing columns needs a backfill + check before constraint.
- `JSON → JSONB` and `timestamp → timestamptz` rewrite tables; fine at current scale, run in a maintenance window.
- No backups configured (assumed) → enable Coolify scheduled Postgres backups before Phase 5.

### Deployment
- Coolify Docker Compose build pack builds 3 images on one server → build time/disk; consider prebuilt images from CI (GHCR) later.
- Worker and api share an image; separate Coolify services with different commands.

### Assumptions (please confirm or correct)
1. Single Coolify server; < 1 000 users; analysis volume < 1 job/s.
2. Production emotion model is pretrained BERT (GoEmotions); Bi-LSTM and Random-Forest remain research artefacts, not deployed.
3. Topic model in prod is Gensim LDA (20 topics); LLM topics not required.
4. The Flutter app is not yet in public app stores (if it is, deprecated routes stay longer).
5. There is (or will be) production data that must be preserved, so migrations are stamped not recreated.
6. The current uncommitted work on `4-add-bert-and-lda` is wanted and lands before refactoring.
7. GitHub Actions is acceptable for CI.

---

## 9. First 10 tasks (PR-sized, in order)

| # | Task | Files | Done when |
|---|---|---|---|
| 1 | **Land WIP** on `4-add-bert-and-lda` (review, commit, merge to `main`); refactor branches start from clean `main`. | current diff | `main` contains BERT/LDA work; `git status` clean |
| 2 | **Fix insights leak:** remove `SimpleCache` from `InsightsAggregator` (per-user stats over a few hundred rows are cheap); delete no-op `invalidate_cache` calls. | `ml/services/insights_aggregator.py`, `insights_service.py`, `routers/journal.py`, `routers/ml.py` | test: two users with equal entry counts get different insights |
| 3 | **Secrets from env:** `core/config.py` (pydantic-settings) for `SECRET_KEY`, DB, CORS origins, `ENV`; `auth.py` reads it; startup fails if `ENV=prod` and secret is default/short. | `app/auth.py`, `app/database.py`, `app/main.py`, `.env.example` | forged token with old secret → 401 |
| 4 | **LLM topics opt-in:** default `TOPIC_MODELER_TYPE=gensim`; `llm` requires `ALLOW_EXTERNAL_LLM=true` else falls back with a warning. | `ml/services/topic_modeler.py`, `ml/.env.example` | unit test for fallback |
| 5 | **Test harness + CI:** `backend/tests/conftest.py` (Postgres `db-test` service, transactional fixture, `TestClient`, user/token factory, fake analyzer patched in place of `run_ml_analysis`); `.github/workflows/ci.yml` running backend + ml tests. Split dev deps from runtime requirements. | new | CI green on an empty test |
| 6 | **Characterization tests — auth:** register/login/refresh/export/delete, incl. 400/401/422 shapes. | `backend/tests/integration/test_auth.py` | tests pass on current code |
| 7 | **Characterization tests — journal + ml/insights:** CRUD, cross-user 404s, exports JSON/CSV, retry-analysis, all `/ml/*` insights shapes (fake analyzer). Record which status codes Flutter depends on. | `test_journal.py`, `test_insights.py` | tests pass on current code |
| 8 | **Alembic baseline:** `alembic init`, env reads settings, autogenerate baseline from current models, remove `create_all`; document `alembic stamp head` for existing DBs; CI runs `upgrade head` on empty DB. | `backend/migrations/`, `app/main.py`, `docs/SETUP.md` | fresh DB via Alembic == current schema |
| 9 | **Error contract:** `core/errors.py` (`AppError` + subclasses), handlers for `AppError`, `RequestValidationError`, `HTTPException`, `Exception`; request-id middleware; services raise domain errors instead of `ValueError`. | `app/core/errors.py`, `app/main.py`, services, routers | all errors match `ErrorOut`; characterization tests updated only for the documented 400→409 change |
| 10 | **De-duplicate analysis writes:** `AnalysisService.apply_result/reset/mark_failed`; replace the 3 copies in `journal.py`/`ml.py`; `reset` clears every analysis field (fixes stale `mood_category`/distributions). | `app/services/analysis_service.py`, `repositories/journal_repository.py`, routers | one writer of analysis columns (grep), tests green |

Tasks 2–4 are hotfixes and can ship to production immediately after Task 1.

---

## Approval adjustments (user, 2026-10-23)

- Approved: strangler refactor; Flutter + FastAPI + PostgreSQL + separate stateless ML service; insights aggregation moves to backend; Postgres queue with `FOR UPDATE SKIP LOCKED` (no Redis/Celery); `ML_MODE=inprocess` only as a transitional fallback.
- Phase 0 adds Task 0.5: rotate the JWT secret and document that all users must re-authenticate.
- Rules: one PR-sized task at a time; no next phase until CI, characterization tests, staging deployment and smoke tests pass; never log journal content; never expose the ML service publicly; ask the user before any destructive migration, secret rotation, or production deployment.
