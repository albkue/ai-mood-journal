# ADR-002: PostgreSQL-backed analysis job queue

**Status:** Accepted
**Date:** 2026-10-23
**Feature:** platform-redesign
**Author:** 10x-Team (Architect + Staff Engineer)

## Context
Analysis runs via FastAPI BackgroundTasks inside the API process; work is lost on restart, and `/ml/entries/analyze-all` runs inference synchronously. Load is under 1 job/s.

## Decision
`journal_entries.analysis_status` is the queue. A worker process (backend image, separate Coolify service) claims rows with `SELECT ... FOR UPDATE SKIP LOCKED LIMIT n`, calls MLClient in batch, writes through `AnalysisService.apply_result`, retries with exponential backoff (`analysis_attempts`, `next_attempt_at`), and marks `failed` after 5 attempts. No Redis or Celery.

## Alternatives Considered
| Alternative | Pros | Cons | Why Not |
|---|---|---|---|
| Keep BackgroundTasks | No work | Loses jobs, blocks API | Reliability |
| Celery/RQ + Redis | Built-in retries/scheduling | Extra infra to run and monitor | Overkill at this load |
| LISTEN/NOTIFY push | Lower latency | More moving parts | 2 s polling is enough |

## Consequences
### Positive
- Jobs survive restarts; no new infrastructure; idempotent retries.
### Negative
- Up to 2 s added latency; queue columns on the entries table.
### Risks
- Long-held row locks if a batch hangs: per-batch timeout, batches of 10 or fewer.

## Dependencies
- Alembic (Phase 2) for new columns; ADR-001 for the client.
