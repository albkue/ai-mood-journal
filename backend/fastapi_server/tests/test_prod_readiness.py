"""
Phase 6 production readiness tests:
- /health and /ready endpoints (including 503 when DB is unreachable)
- /health and /ready are exempt from rate limiting
- TRUST_PROXY_HEADERS=True isolates rate-limit buckets by X-Forwarded-For client IP
"""
from app.core.config import Settings
import app.main as main_module
from tests.conftest import PASSWORD, assert_error


def test_health_and_ready_ok(client):
    assert client.get("/health").status_code == 200
    r = client.get("/ready")
    assert r.status_code == 200
    assert r.json() == {"status": "ready"}


def test_ready_returns_503_when_db_down(client, monkeypatch):
    class _BrokenEngine:
        def connect(self):
            raise RuntimeError("db down")

    monkeypatch.setattr(main_module, "engine", _BrokenEngine())
    r = client.get("/ready")
    assert_error(r, 503, "service_unavailable", "Database unavailable")


def test_health_and_ready_exempt_from_rate_limit(client):
    for _ in range(70):
        assert client.get("/health").status_code == 200
        assert client.get("/ready").status_code == 200


def test_trusted_proxy_headers_isolate_rate_limit_by_xff(client, make_user, monkeypatch):
    user, _ = make_user()
    monkeypatch.setattr(
        main_module,
        "get_settings",
        lambda: Settings(env="test", trust_proxy_headers=True),
    )

    # Exhaust the 5/min login limit for client IP 203.0.113.10 behind Traefik
    for _ in range(5):
        r = client.post(
            "/api/v1/auth/login",
            json={"username": user["username"], "password": "wrong"},
            headers={"X-Forwarded-For": "203.0.113.10, 10.0.0.1"},
        )
        assert r.status_code == 401

    blocked = client.post(
        "/api/v1/auth/login",
        json={"username": user["username"], "password": PASSWORD},
        headers={"X-Forwarded-For": "203.0.113.10, 10.0.0.1"},
    )
    assert blocked.status_code == 429

    # A different user behind the same proxy IP is NOT blocked
    other_ip = client.post(
        "/api/v1/auth/login",
        json={"username": user["username"], "password": PASSWORD},
        headers={"X-Forwarded-For": "198.51.100.42, 10.0.0.1"},
    )
    assert other_ip.status_code == 200
