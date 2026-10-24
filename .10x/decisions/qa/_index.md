# QA - index
## Phase 1 safety net (platform-redesign)
- Backend suite: 68 tests (config 7, smoke 3, auth 24, journal/ml 34), real Postgres, fake ML. ML suite: 12 (mostly vacuous print-style tests, see SDE notes).
- Characterization rule: refactor PRs (Phases 2-4) must keep these green unchanged, except tests named *_known_gap or changes listed in the spec (400->409, 422 envelope), updated in the same PR and called out.
- Not covered: Flutter, Docker image build, real ML models, concurrency.

## Phase 2 foundations
- Suite: 84 backend tests (adds errors 4, request_id 6, logging 6; envelope/409 updates in characterization tests as planned). Schema built through Alembic in every run.
- Content-never-logged is enforced by tests that are mutation-checked.
