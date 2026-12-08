# DBA - index
- [DISCOVERED] Schema via create_all; Alembic unused. Nullable FK/columns, no cascade, no (user_id, created_at) index, naive timestamps, JSON not JSONB. clear_analysis leaves mood_category/distributions stale.
- Plan: Alembic baseline + stamp (Phase 2); hardening (Phase 5; destructive steps need user approval).

## platform-redesign
- 2.1: Alembic adopted. Baseline `0001_baseline` == old create_all schema (verified by pg_dump diff). Pre-Alembic DBs: `alembic stamp 0001_baseline`; never `upgrade` from zero on them.
- Migration rule: every revision has a working downgrade(); destructive ones need user approval; CI runs upgrade head on an empty DB via the test fixture.
- 3.6: one commit per service unit of work; repositories flush only. Request session closed without commit on any error -> no partial writes.
