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
| 0.1 | Review + land WIP on `4-add-bert-and-lda` | done (local only, per user: not pushed) |
| 0.2 | Remove cross-user insights cache + regression test | done (branch phase0/remove-insights-cache) |
| 0.3 | pydantic-settings for JWT/DB/CORS; fail prod startup on weak secret | done (branch phase0/settings) |
| 0.4 | External LLM topics opt-in (`ALLOW_EXTERNAL_LLM`), default gensim | done (branch phase0/llm-opt-in) |
| 0.5 | Rotate JWT secret + document forced re-login (**needs user approval**) | runbook done (docs/SECRET_ROTATION.md); rotation awaiting user |

## Phase gates (all required before next phase)
CI green, characterization tests green, staging deploy, smoke test, user sign-off.

## Later phases
1 Safety net, 2 Foundations, 3 Backend modules, 4 ML extraction, 5 Data hardening, 6 Coolify prod, 7 Flutter + cleanup

## Blockers
- Phase 0 gate (user decision 2026-10-23): local tests green + user review. Full gate from Phase 1.
- Branches stay local (user decision); Phase 0 tasks are stacked branches.
