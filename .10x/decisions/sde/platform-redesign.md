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
