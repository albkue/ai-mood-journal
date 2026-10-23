# DBA - index
- [DISCOVERED] Schema via create_all; Alembic unused. Nullable FK/columns, no cascade, no (user_id, created_at) index, naive timestamps, JSON not JSONB. clear_analysis leaves mood_category/distributions stale.
- Plan: Alembic baseline + stamp (Phase 2); hardening (Phase 5; destructive steps need user approval).
