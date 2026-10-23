# ADR-001: Separate stateless ML inference service

**Status:** Accepted
**Date:** 2026-10-23
**Feature:** platform-redesign
**Author:** 10x-Team (Architect + Staff Engineer)

## Context
ML code is imported into the FastAPI process through sys.path hacks, models load at import, torch/transformers inflate the backend image to several GB, and inference runs in API workers. Insights aggregation (plain statistics) is mixed into the ML package.

## Decision
Create `ml_service`: a FastAPI app that only does inference (text to emotion, topic, mood score), has no DB connection and no notion of users, and is reachable only on the internal Coolify network with an `X-Internal-Token` header. The backend talks to it through an `MLClient` protocol. Insights aggregation moves to the backend `insights` module. `ML_MODE=inprocess` is a transitional fallback during cutover only, then removed.

## Alternatives Considered
| Alternative | Pros | Cons | Why Not |
|---|---|---|---|
| In-process package | Smallest change | Keeps image size, coupling, API latency spikes | Does not fix the boundary |
| Celery workers running models | Mature tooling | Redis + broker ops for tiny load | Overkill |
| Full rewrite | Clean slate | High risk | Ruled out by user |

## Consequences
### Positive
- Backend image drops torch; ML deploys and rolls back independently; clear, testable contract.
### Negative
- One more container and a network hop; the contract must be versioned.
### Risks
- ML service exposed publicly by misconfiguration: no Traefik labels, token check, smoke test asserts it is unreachable externally.
- Model memory (about 1.5-2 GB): confirm server size before Phase 4.

## Dependencies
- ADR-002 feeds the service. Constrains: no synchronous inference on write paths.
