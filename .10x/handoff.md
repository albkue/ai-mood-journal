# Handoff

**From:** SDE (Phase 3, task 3.6) **To:** Phase 3 continuation (3.7), then Phase 4

- Branch stack (local only): ... -> phase3/[hotfix-token-type, hotfix-rate-limiter, module-layout, analysis-service, export-serializer, insights-module, dto-validation] -> phase3/service-transactions (HEAD).
- Tests: 125 backend tests, 11 ML tests. Run via pinned venv `backend/fastapi_server/.venv` after starting test DB (`docker compose --profile test up -d db-test`). Global Python is drifted and shows 2 false 401-vs-403 failures.
- Phase 3 done through 3.6: module layout, AnalysisService.apply_result/reset, single export serializer, insights aggregator, DTO validation, repositories stop committing / services own transactions.
- Open in Phase 3: 3.7 coverage >= 80% on backend/app.
- Open carried items: JWT rotation (0.5, user decision pending); push for CI (branches local only); dev DB `alembic stamp 0001_baseline` before any deploy to an existing DB.
- Decision: Go backend rewrite deferred to Phase 8, after Phase 7 (ADR-003). No strangler migration; ML stays Python (ADR-001).
- Untracked: `ml/lda_presentation.html` (ML phase output; track with Phase 4 work or user decision).
- Next: 3.7 coverage gate, then Phase 4 (ML extraction).
