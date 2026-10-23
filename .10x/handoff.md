# Handoff

**From:** SDE (Phase 1.1) **To:** SDE (Phase 1.2), then QA for Phase 1 gate

- Branch stack (local only): ... -> phase0/llm-opt-in -> phase1/test-harness (HEAD).
- Run tests: `docker compose --profile test up -d db-test`, then `backend/fastapi_server/.venv/Scripts/python -m pytest -q`.
- Next: 1.2 characterization tests for auth (register/login/refresh/export/delete; 400/401/422 shapes) on current behaviour, no code changes.
- Open with user: JWT secret rotation (0.5); pushing so CI can run before the Phase 1 gate.
