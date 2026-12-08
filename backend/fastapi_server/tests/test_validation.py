"""Request limits added in 3.5. Validation applies to new input only, never to login."""
import pytest

from app.auth.models import User
from app.core.db import SessionLocal
from app.core.security import get_password_hash
from conftest import assert_error

API = "/api/v1"


def _register(client, username="valid_user", password="long-enough-pw", email=None):
    return client.post(f"{API}/auth/register", json={
        "email": email or f"{username}@example.com", "username": username, "password": password})


def _fields(r):
    return [e["field"] for e in r.json()["errors"]]


@pytest.mark.parametrize("username, ok", [
    ("abc", True), ("a" * 50, True), ("a.b-c_9", True),
    ("ab", False), ("a" * 51, False), ("has space", False), ("émile", False),
])
def test_username_rules(client, username, ok):
    r = _register(client, username=username)
    assert r.status_code == (200 if ok else 422), r.text


def test_password_byte_limit_for_bcrypt(client):
    assert _register(client, "ascii72", password="a" * 72).status_code == 200
    r = _register(client, "ascii73", password="a" * 73)
    assert_error(r, 422, "validation_error", "Request validation failed")
    assert _fields(r) == ["password"]
    # 25 x 3-byte chars = 75 bytes, though only 25 characters
    assert _register(client, "multibyte", password="€" * 25).status_code == 422


def test_existing_user_with_short_password_can_still_log_in(client):
    with SessionLocal() as db:
        db.add(User(email="old@example.com", username="old user", hashed_password=get_password_hash("abc")))
        db.commit()
    r = client.post(f"{API}/auth/login", json={"username": "old user", "password": "abc"})
    assert r.status_code == 200


def test_entry_title_and_content_limits(client, make_user):
    _, h = make_user()
    ok = client.post(f"{API}/journal/entries", json={"title": "t" * 200, "content": "c" * 50_000}, headers=h)
    assert ok.status_code == 200
    too_long_title = client.post(f"{API}/journal/entries", json={"title": "t" * 201, "content": "x"}, headers=h)
    assert too_long_title.status_code == 422 and _fields(too_long_title) == ["title"]
    eid = ok.json()["id"]
    r = client.put(f"{API}/journal/entries/{eid}", json={"content": "c" * 50_001}, headers=h)
    assert r.status_code == 422 and _fields(r) == ["content"]


def test_empty_content_is_still_400(client, make_user):
    _, h = make_user()
    assert_error(client.post(f"{API}/journal/entries", json={"content": ""}, headers=h),
                 400, "bad_request", "Content cannot be empty")


def test_analyze_text_limits(client, make_user):
    _, h = make_user()
    assert client.post(f"{API}/ml/analyze", json={"text": "x" * 10_000}, headers=h).status_code == 200
    assert client.post(f"{API}/ml/analyze", json={"text": "x" * 10_001}, headers=h).status_code == 422
    assert client.post(f"{API}/ml/analyze", json={"text": ""}, headers=h).status_code == 422
