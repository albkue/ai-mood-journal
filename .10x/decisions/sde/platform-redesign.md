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
