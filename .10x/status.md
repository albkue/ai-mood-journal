# Status

**Feature:** platform-redesign
**Phase:** Planning Complete -> Implementation: Phase 0 (Stabilize)
**Updated:** 2026-10-23

## Artifacts
- Spec: `specs/2026-10-23-platform-redesign-design.md` (Approved with adjustments)
- ADRs: ADR-001 ML inference service boundary, ADR-002 Postgres-backed analysis queue

## Phase 0 - Stabilize
| # | Task | Status |
|---|---|---|
| 0.1 | Review + land WIP on `4-add-bert-and-lda` | committed 9aece4d; push + PR to main awaiting user |
| 0.2 | Remove cross-user insights cache + regression test | todo |
| 0.3 | pydantic-settings for JWT/DB/CORS; fail prod startup on weak secret | todo |
| 0.4 | External LLM topics opt-in (`ALLOW_EXTERNAL_LLM`), default gensim | todo |
| 0.5 | Rotate JWT secret + document forced re-login (**needs user approval**) | todo |

## Phase gates (all required before next phase)
CI green, characterization tests green, staging deploy, smoke test, user sign-off.

## Later phases
1 Safety net, 2 Foundations, 3 Backend modules, 4 ML extraction, 5 Data hardening, 6 Coolify prod, 7 Flutter + cleanup

## Blockers
- No CI and no staging environment exist yet. Phase 0 gate can only be "local tests green + user review" until CI (Phase 1) and staging exist. Flagged to user.
