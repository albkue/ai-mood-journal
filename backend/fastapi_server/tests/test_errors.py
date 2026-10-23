"""Error envelope contract (app/core/errors.py)."""
from fastapi.testclient import TestClient

from app.main import app
from app.routers import journal as journal_router
from conftest import assert_error


def test_unknown_route_uses_envelope(client):
    assert_error(client.get("/api/v1/nope"), 404, "not_found", "Not Found")


def test_wrong_method_uses_envelope(client):
    assert_error(client.patch("/health"), 405, "method_not_allowed", "Method Not Allowed")


def test_oversized_body_uses_envelope(client, make_user):
    _, h = make_user()
    r = client.post("/api/v1/journal/entries", content=b"x" * 100_001,
                    headers={**h, "Content-Type": "application/json"})
    assert_error(r, 413, "payload_too_large", "Request body too large")


def test_unhandled_error_is_500_without_internals(make_user, monkeypatch):
    _, h = make_user()

    def boom(*args, **kwargs):
        raise RuntimeError("leaky internal detail: dear diary")

    monkeypatch.setattr(journal_router.journal_service, "get_entries", boom)
    with TestClient(app, raise_server_exceptions=False) as c:
        r = c.get("/api/v1/journal/entries", headers=h)
    assert_error(r, 500, "internal_error", "Internal server error")
    assert "dear diary" not in r.text
