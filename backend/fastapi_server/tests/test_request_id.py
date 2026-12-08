"""X-Request-ID contract (app/core/request_id.py)."""


def test_every_response_has_a_unique_request_id(client):
    a = client.get("/health").headers["x-request-id"]
    b = client.get("/health").headers["x-request-id"]
    assert a and b and a != b


def test_safe_client_request_id_is_reused(client):
    r = client.get("/health", headers={"X-Request-ID": "mobile-abc.123_X"})
    assert r.headers["x-request-id"] == "mobile-abc.123_X"


def test_unsafe_client_request_id_is_replaced(client):
    for bad in ["has space", "x" * 65, "line\nbreak", "<script>"]:
        r = client.get("/health", headers={"X-Request-ID": bad})
        assert r.headers["x-request-id"] != bad
        assert len(r.headers["x-request-id"]) == 32


def test_error_body_request_id_matches_header(client):
    r = client.get("/api/v1/nope", headers={"X-Request-ID": "trace-1"})
    assert r.json()["request_id"] == "trace-1"
    assert r.headers["x-request-id"] == "trace-1"


def test_rate_limited_response_has_request_id(client):
    for _ in range(3):
        client.post("/api/v1/auth/register", json={})
    r = client.post("/api/v1/auth/register", json={})
    assert r.status_code == 429
    assert r.json()["request_id"] == r.headers["x-request-id"]


def test_cors_exposes_request_id_to_browsers(client):
    r = client.get("/health", headers={"Origin": "http://localhost:3000"})
    assert "x-request-id" in r.headers["access-control-expose-headers"].lower()
