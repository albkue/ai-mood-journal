# CTO - platform-redesign
- Verdict: refactor, not buy/rewrite. Keep stack.
- Redis/Celery rejected for now (load < 1 job/s); revisit if throughput or scheduling needs grow.
- Privacy is a product requirement: journal text never leaves the system unless `ALLOW_EXTERNAL_LLM=true`.
