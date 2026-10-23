# Security - index
- [DISCOVERED] CRITICAL hard-coded JWT secret (backend/fastapi_server/app/auth.py:11).
- [DISCOVERED] CRITICAL insights cache not user-scoped (ml/services/insights_aggregator.py).
- [DISCOVERED] HIGH journal text sent to external LLM by default (ml/.env.example).
- [DISCOVERED] MEDIUM stateless refresh tokens; rate limiter keyed on proxy IP.
- [DISCOVERED] LOW unbounded /ml/analyze text.
