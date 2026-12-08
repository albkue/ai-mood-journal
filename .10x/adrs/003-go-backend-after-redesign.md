# ADR-003: Finish the FastAPI redesign before any Go backend rewrite

**Status:** Accepted
**Date:** 2026-11-04
**Feature:** platform-redesign
**Author:** 10x-Team (decision by user)

## Context
The user plans to move the backend from Python/FastAPI to Go. Phase 3 (Backend modules) is nearly complete (3.0a–3.6 done, 125 tests green on a pinned venv; 3.7 coverage todo), with Phases 4–7 still ahead. A full Go rewrite discards the Python-specific Phase 0–3 investment: 125 characterization tests, error envelope, request-id middleware, JSON logging, module layout, DTO validators, transaction discipline, Alembic.

## Decision
Finish the platform-redesign as specified (Phases 3–7, all in FastAPI). The Go backend becomes a separate later phase — a complete, clean rewrite of the API against the already-stable redesigned system ("Phase 8", post Phase 7). No strangler-fig migration: the app is single-developer, and running two backends + two deploy targets on Coolify is more operational cost than a managed sequential rewrite.

## Alternatives Considered
| Alternative | Pros | Cons | Why Not |
|---|---|---|---|
| Pivot to Go now (abandon 3.7+) | Fastest to Go | Bins phases of verified work right before completion; rewrite targets an unstable system | Discards momentum |
| Strangler: new endpoints in Go alongside FastAPI | Incremental, resume-ready early | Two runtimes to build/deploy/monitor for a single dev | Operational overhead beats benefit at this scale |

## Consequences
### Positive
- The redesign lands first; the eventual Go rewrite is done once, against a known-good API contract and behavior suite (the characterization tests double as the port spec).
- ML stays Python regardless (ADR-001 boundary), so the Go scope is limited to the API/worker, not ML.

### Negative
- Phase 0–3 investment is eventually discarded; Go-version tests are written fresh rather than ported line-for-line.
- Single-dev context: real benefit (performance) at this scale is modest; the payoff is mainly deploy simplification (static binary) and language goals.

### Risks
- Scope creep across the rewrite boundary; the API contract must be frozen and tested before Phase 8 starts.
- Dependency risk if drivers/middleware coverage differs (JWT, bcrypt, rate limiting, golang-migrate vs Alembic).

## Dependencies
- ADR-001 (ML inference service boundary — ML stays Python in Go phase).
- ADR-002 (Postgres queue — worker pattern ports to Go without new infra).
- Sequencing: after Phase 7 (Flutter + cleanup).
