# Status

**Feature:** platform-redesign
**Phase:** Phase 0 signed off (2026-10-23) -> Phase 1 (Safety net) tasks done; gate pending (CI run needs push)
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
| 0.5 | Rotate JWT secret + document forced re-login (**needs user approval**) | runbook done; rotation still awaiting user (carried open past Phase 0 sign-off) |

## Phase 1 - Safety net
| # | Task | Status |
|---|---|---|
| 1.1 | Test harness + CI (+ bcrypt pin) | done locally (branch phase1/test-harness); CI unverified: branch not pushed |
| 1.2 | Characterization tests - auth | done (branch phase1/characterize-auth), 24 tests |
| 1.3 | Characterization tests - journal + ml/insights | done (branch phase1/characterize-journal), 34 tests; suite 68 passed x3 |

## Phase gates (all required before next phase)
CI green, characterization tests green, staging deploy, smoke test, user sign-off.

## Later phases
1 Safety net, 2 Foundations, 3 Backend modules, 4 ML extraction, 5 Data hardening, 6 Coolify prod, 7 Flutter + cleanup

## Blockers
- Phase 0 gate (user decision 2026-10-23): local tests green + user review. Full gate from Phase 1.
- Branches stay local (user decision); Phase 0 tasks are stacked branches.
- Phase 1 gate needs CI green, but branches are local only: CI cannot run until something is pushed. Ask user before the gate.
