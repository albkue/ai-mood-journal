# Architect - platform-redesign
See spec sections 3-5.
- ml-service: stateless, internal network only, `X-Internal-Token`; `/v1/analyze`, `/v1/analyze/batch`, `/v1/models`, `/health`, `/ready`.
- Worker claims `pending` rows with `FOR UPDATE SKIP LOCKED`, exponential retry, 5 attempts then `failed`.
- `MLClient` protocol: `HttpMLClient` (target), `InProcessMLClient` (transitional, removed after Phase 4 soak).
- Insights aggregation lives in backend `insights` module; no cache until p95 > 300 ms; any future cache keyed by user_id.
- 3.4: insights now in backend app/insights; ml/ holds inference only. Canonical /insights/*, legacy /ml/* insight paths deprecated (remove in Phase 7).
