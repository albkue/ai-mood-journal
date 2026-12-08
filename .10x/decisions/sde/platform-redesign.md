# SDE - platform-redesign

## 0.1 Land WIP (commit 9aece4d on 4-add-bert-and-lda)
- Reviewed diff. Committed: /ml/topic-patterns + /ml/entries/{id}/explanation (both user-scoped), ML sys.path resolution for Docker, compose /ml mount + DB port 5433, Flutter models/screens/api_service (baseUrl -> 10.0.2.2:8000/api/v1), train_lda default 20 topics, LDA docs.
- Excluded: ml/lda_presentation.html (0-byte file) - left untracked.
- Verification: ml tests 7 passed (keyword predictor + gensim); `flutter analyze` 0 errors, 1 warning (unused `_dailyInsights` field), 4 infos; backend routers py_compile OK. No backend tests exist yet (Phase 1).
- Known issues carried forward: new endpoints go through the leaking aggregator cache (fixed by 0.2); sys.path hack remains (removed in Phase 4).
- User decision: keep local, do not push. Later tasks stack on this branch.

## 0.2 Remove insights cache (branch phase0/remove-insights-cache)
- Deleted SimpleCache and every cache get/set in ml/services/insights_aggregator.py; removed invalidate_cache from aggregator, InsightsService, routers/journal.py, routers/ml.py.
- Side fix: old invalidate_cache(None) called a non-existent SimpleCache.clear().
- Test: ml/tests/test_insights_isolation.py fails on the old code, passes on the new. ML suite 8 passed.
- Also resolves the automated security-review finding on the new /ml/topic-patterns endpoint (same root cause).

## 0.3 Settings (branch phase0/settings, commits 8ef40d2, 1ea4a5d)
- app/core/config.py: Settings for ENV, SECRET_KEY, JWT expiry, DB_*, CORS_ORIGINS. auth.py keeps its module constants but sources them from Settings (minimal diff). database.py and main.py CORS read Settings.
- ENV=prod + default/short secret -> startup ValidationError; hide_input_in_errors=True so the error never echoes DB password or secret.
- Deviation: load_dotenv() kept in config.py (ponytail note) because in-process ML reads EMOTION_PREDICTOR_TYPE/TOPIC_MODELER_TYPE from os.environ; removing it silently switched BERT -> keyword. Remove in Phase 4.
- Tests: backend/fastapi_server/tests/test_config.py, 7 passed.
- Risk to verify in Docker: pinned pydantic 2.5 / pydantic-settings 2.1 (tested locally on 2.12 / 2.15).

## 0.4 LLM opt-in (branch phase0/llm-opt-in, commit 12ac5e5)
- get_topic_modeler: `llm` only when ALLOW_EXTERNAL_LLM=true, else warning + gensim. ml/.env.example defaults to gensim. Removed raw LLM response print.
- Tests: ml/tests/test_llm_opt_in.py; ML suite 12 passed.
- Note: local ml/.env sets TOPIC_MODELER_TYPE=llm; now ignored unless opted in.

## 0.5 Secret rotation
- docs/SECRET_ROTATION.md written. Rotation itself not performed: needs user approval and Coolify access.

## 1.1 Test harness + CI (branch phase1/test-harness, commit 1a682b8)
- backend/fastapi_server/tests/conftest.py: env set before app import; real Postgres (compose `db-test` profile test, port 5434, tmpfs; CI postgres service on 5432); TRUNCATE after each test; rate-limiter reset by walking app.middleware_stack; FakeAnalyzer patched into services.entry_analyzer._analyzer and ml_router.insights_service.entry_analyzer; make_user fixture.
- tests/test_smoke.py (3) + test_config.py (7): 10 passed on the pinned versions (fastapi 0.104.1, pydantic 2.5.0, pydantic-settings 2.1.0, starlette 0.27) in backend/fastapi_server/.venv. That also settles the 0.3 risk about pinned versions.
- Bug found + fixed: unpinned bcrypt resolved to 5.0, and passlib 1.7.4 fails to hash with it, so register/login were broken on any fresh install/Docker build. Pinned bcrypt==4.0.1.
- requirements split: requirements.txt (runtime), requirements-ml.txt (torch/transformers; Dockerfile installs both), requirements-dev.txt (pytest, httpx). pytest/httpx no longer ship in the runtime image.
- .github/workflows/ci.yml: backend + ml jobs. Not yet run on GitHub (branch not pushed).
- Tech debt: ml/tests are print scripts that `return bool` and pass vacuously (e.g. LDA test passes without model). Convert to asserts in Phase 3/4 when the ML service moves. No Flutter CI yet (default widget_test is stale) -> Phase 7.

## 1.2 Auth characterization (branch phase1/characterize-auth)
- tests/test_auth_characterization.py: 24 tests; suite 34 passed, stable over 4 runs.
- Known gaps pinned (update the test in the PR that fixes each):
  - passwords of any length accepted (fix with DTO validation, Phase 3)
  - old refresh token valid after rotation (jti table, Phase 5)
  - refresh token accepted as access token: get_current_user ignores `type` claim (new finding, small security fix, Phase 3 or earlier)
  - rate limiter: per-IP list shared across all paths, compared with current path's limit -> any 3 requests block /register, any 5 block /login; behind Traefik all users share an IP (new finding; likely live outage once deployed; Phase 6 or pull forward)
- Missing bearer header -> 403 "Not authenticated" (HTTPBearer on FastAPI 0.104), not 401.

## 1.3 Journal + ML characterization (branch phase1/characterize-journal)
- tests/test_journal_characterization.py: 34 tests; full suite 68 passed, 3 consecutive runs.
- Flutter depends on: GET /journal/entries, POST /journal/entries (200|201), GET /ml/insights, GET /ml/daily-insights, POST /auth/register, POST /auth/login - all 200. DELETE 200->204 is safe for Flutter.
- Known gaps pinned: stale mood_category/distributions after failed re-analysis; /journal/insights trend from unordered rows (nondeterministic, so only the value set is asserted); no list limit cap; export field names differ; /journal/insights vs /ml/insights trend disagree on the same data ("Stable" vs "declining").

## Phase 1 gate
- Waived by user ("start phase 2") with CI not yet run on GitHub. CI must still go green once pushed.

## 2.1 Alembic baseline (branch phase2/alembic-baseline, commit d2eaed8)
- migrations/versions/0001_baseline_schema.py autogenerated; pg_dump --schema-only identical to create_all (except alembic_version); downgrade/upgrade round-trip; `alembic check` clean.
- create_all removed from app/main.py. Tests: session fixture drops/recreates public schema (only if DB_NAME ends with _test) and runs `alembic upgrade head`; 68 passed x2.
- env.py: URL from Settings; fileConfig(disable_existing_loggers=False) so later app loggers survive.
- Dev compose: `alembic upgrade head && uvicorn ...`. Existing dev volumes must `alembic stamp 0001_baseline` once (docs/SETUP.md).

## 2.2 Error envelope (branch phase2/error-envelope)
- app/core/errors.py: AppError subclasses + error_response() + register_error_handlers(). Generic HTTPException mapped to code by status (bad_request, unauthorized, forbidden, not_found, ...).
- Contract changes (both in spec 5.1): register duplicates 400->409; 422 detail = "Request validation failed" + errors[{field, message}] (no input values).
- Deviation from spec catalogue: retry-analysis on non-failed entry keeps status 400 (code analysis_not_failed) instead of 409, to avoid an unplanned status change.
- HTTPBearer missing header stays 403 code "forbidden" (pinned; revisit with auth fixes).
- Tests: assert_error helper in conftest; characterization tests updated only for envelope/409; new tests/test_errors.py (404, 405, 413, 500 hides internals). 72 passed.
- Note for 2.4: uvicorn/ServerErrorMiddleware still prints tracebacks with exception messages; ensure logging config never includes request bodies.

## 2.3 Request ID (branch phase2/request-id)
- app/core/request_id.py RequestIdMiddleware (pure ASGI, added last = outermost). Client X-Request-ID reused only if ^[A-Za-z0-9._-]{1,64}$, else uuid4 hex. Stored in scope state + `request_id_var` ContextVar (for 2.4 log records).
- error_response sets the header itself because the Exception handler runs in ServerErrorMiddleware, outside user middleware.
- CORS: allow + expose X-Request-ID.
- assert_error now also checks body request_id == response header. 78 passed.

## 2.4 JSON logging (branch phase2/json-logging, commit a50343e)
- app/core/logging.py: JsonFormatter, setup_logging(LOG_LEVEL), AccessLogMiddleware (inside RequestId, outside rate limiter). uvicorn.access disabled; uvicorn/uvicorn.error propagate to the JSON root handler.
- user_id: get_current_user sets request.state.user_id (the access log reads scope state, because BaseHTTPMiddleware layers break contextvar propagation upward) and user_id_var (for in-request records).
- engine hide_parameters=True; journal ML failure logs error_type only.
- Tests: tests/test_logging.py (6). Mutation-checked: reintroducing str(e) or hide_parameters=False makes 3 tests fail. Suite 84 passed. Verified real uvicorn output is JSON.
- Debt: ml/services still print() plain-text status/errors (some include exception messages). Moves to ml_service logging in Phase 4.
- 2.4 follow-up (automated security review): JsonFormatter drops exception messages from tracebacks (types + frames only, chained causes included). +2 tests, both fail on the old formatter. Suite 86 passed.

## Phase 2 gate
- Signed off by user 2026-10-24 with CI/staging waived.

## 3.0a Token type hotfix (branch phase3/hotfix-token-type)
- get_current_user requires payload type == "access". Flutter sends refresh tokens only in the /auth/refresh body: unaffected.

## 3.0b Rate limiter hotfix (branch phase3/hotfix-rate-limiter)
- Buckets: (ip, path) for /auth/login (5) and /auth/register (3); (ip, "*") for everything else (60). Idle-key eviction above 10k keys. Window uses window_seconds (was hard-coded 60).
- Real client IP behind Traefik needs uvicorn FORWARDED_ALLOW_IPS (documented in docs/SETUP.md; set in Phase 6).
- Two tests (logging, request_id) had relied on the bug to get a 429; now trigger the register limit directly. Suite 89 passed x2.

## 3.1 Module layout (branch phase3/module-layout)
- git mv into app/core (db, security, repository), app/auth, app/journal, app/analysis (the /ml router), app/shared. models.py and schemas.py split per module.
- Deviation: no shims (proposed earlier) - nothing external imports these paths; imports updated directly.
- app/auth/models.py imports app.journal.models at the bottom so the relationship resolves when auth is imported alone.
- insights/ module not created yet: lands in 3.4 with the aggregator move. run_ml_analysis still lives in journal/router.py until 3.2.
- Verified: 89 passed; OpenAPI byte-identical (worktree diff); alembic check clean; configure_mappers with auth-only import OK.

## 3.2 AnalysisService (branch phase3/analysis-service)
- app/analysis/service.py is the only writer of analysis columns (grep-verified; remaining hits are reads/exports or create's initial "pending").
- Analyzer resolved per call via services.entry_analyzer.get_entry_analyzer() -> conftest patches one place (insights_service patch removed).
- Writes go through core BaseRepository(JournalEntry), not JournalRepository, to respect the module rule (no cross-module repository use).
- Behaviour kept: /ml/entries/{id}/analyze still raises (500) on ML failure without writing; analyze-all and the background job mark failed. New: failure paths db.rollback() first; analyze-all failures now logged (type only).
- Fixed: reset clears all 6 analysis fields (was 3).

## 3.3 Export serializer (branch phase3/export-serializer)
- app/journal/export.py: entry_to_dict(entry, fields) + ACCOUNT_FIELDS / ENTRIES_JSON_FIELDS / CSV_FIELDS; alias emotion -> sentiment_label; str() timestamps.
- Field names deliberately NOT unified (sentiment_label vs emotion) to avoid breaking clients; unify in a versioned change if wanted.
- JournalService.list_for_export (EXPORT_LIMIT 10_000, unchanged; ponytail note). auth router uses JournalService instead of JournalRepository (module rule).
- Verified byte-identical output of all 3 exports vs pre-change snapshot (timestamps masked but separator kept). tests/test_export.py added. 93 passed.
- Known gap kept: exports truncate silently at 10k entries (GDPR export should be complete) -> consider streaming later.

## 3.4 Insights module (branch phase3/insights-module, commit e5c9310)
- git mv ml/services/insights_aggregator.py -> app/insights/aggregator.py; ml insights_service.py deleted; EntryAnalyzer.analyze_with_explanation (unused) deleted -> ml/ is inference-only (ADR-001).
- app/insights/{schemas (MoodInsight moved here), service, router}. Canonical /insights/*; legacy /ml/* insight paths + /journal/insights are stacked-decorator aliases on deprecated routers with a `Deprecation: true` header dependency.
- JournalRepository.get_analyzed_entries orders by (created_at, id) -> deterministic trends on both endpoints (known gap closed, characterization test pinned to "Declining").
- No response_models on new insight routes yet (bodies unchanged); typed DTOs can come with 3.5.
- OpenAPI diff vs 3.3: removed none, added 7, newly deprecated 8, existing parameters unchanged. operationIds of the moved handlers changed (no generated clients use them).
- Module rule: analysis router now uses JournalService.get_entry; no JournalRepository use outside app/journal.

## 3.5 Request validation (branch phase3/dto-validation)
- UserCreate only: username Field(3..50, ^[A-Za-z0-9_.-]+$), password min 8 + <= 72 UTF-8 bytes (bcrypt). UserBase/User response model unchanged so legacy usernames never fail serialization. Login/delete-account unvalidated (test proves a pre-existing 'old user'/'abc' account still logs in).
- Entries: title <= 200, content <= 50,000 via Field (422; was silent truncation). Sanitizing stays in the router so empty/HTML-only content keeps its 400.
- Deviation from spec: password max is 72 bytes, not 128 chars (bcrypt silently truncates beyond 72 bytes).
- List: limit Query(1..100), skip >= 0. /ml/analyze text 1..10,000.
- Removed: username HTML stripping on register (now 422), unused validate_email.
- Flutter pull-forward (one file): register_screen validators match backend (username rules, 8-char password). flutter analyze clean.
- Tests: 3 pinned tests updated (html username, 1-char password, limit 1000) + register-limit test usernames lengthened; tests/test_validation.py (boundaries). 117 passed.

## 3.6 Service-owned transactions (branch phase3/service-transactions)
- BaseRepository create/update/delete -> flush only. Commits exist only in AuthService (register, delete_account), JournalService (create, update, delete) and AnalysisService (analyze, prepare_retry, failure path).
- Correction to an earlier claim: account deletion was already a single commit; the real split-commit bug was update content+title (2 commits).
- AuthService.delete_account and AnalysisService.prepare_retry absorb logic that lived in routers. JournalService.delete_all_for_user flushes only.
- Tests: tests/test_transactions.py (8). Commit counting via get_db override + after_commit listener; update and repository tests fail on the old code. 125 passed x2.
