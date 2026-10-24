# Security - index
- [DISCOVERED] CRITICAL hard-coded JWT secret (backend/fastapi_server/app/auth.py:11).
- [DISCOVERED] CRITICAL insights cache not user-scoped (ml/services/insights_aggregator.py).
- [DISCOVERED] HIGH journal text sent to external LLM by default (ml/.env.example).
- [DISCOVERED] MEDIUM stateless refresh tokens; rate limiter keyed on proxy IP.
- [DISCOVERED] LOW unbounded /ml/analyze text.
- [FOUND 1.2] MEDIUM refresh token accepted as access token (get_current_user ignores token type).
- [FOUND 1.2] HIGH (availability) rate limiter counts all paths per IP against the current path's limit; behind proxy, 3 requests site-wide block all registration.
- [FIXED 2.4] SQLAlchemy errors echoed bound parameters (journal text) into tracebacks; engine now hide_parameters=True, test enforced.
- [FIXED 2.3] X-Request-ID validated against ^[A-Za-z0-9._-]{1,64}$ (no log injection).
