"""
Characterization tests for /api/v1/auth: they pin CURRENT behaviour (status codes and
response shapes) so the Phase 2-4 refactors can prove they changed nothing by accident.

Tests named `*_known_gap` document behaviour we intend to change. When a planned change
lands, update that test in the same PR and say so in the PR description.
"""
from conftest import PASSWORD, _reset_rate_limits, assert_error

API = "/api/v1/auth"


def _register(client, username="alice", email=None, password=PASSWORD):
    return client.post(
        f"{API}/register",
        json={"email": email or f"{username}@example.com", "username": username, "password": password},
    )


def _login(client, username="alice", password=PASSWORD):
    return client.post(f"{API}/login", json={"username": username, "password": password})


# --- register ---------------------------------------------------------------

def test_register_returns_user_without_password(client):
    r = _register(client)
    assert r.status_code == 200
    body = r.json()
    assert set(body) == {"id", "email", "username", "created_at"}
    assert body["username"] == "alice"
    assert body["email"] == "alice@example.com"


def test_register_duplicate_email_is_409(client):
    # Phase 2.2: 400 -> 409 (documented in spec 5.1; Flutter only checks for 200)
    _register(client, "alice")
    r = _register(client, "alice2", email="alice@example.com")
    assert_error(r, 409, "email_taken", "Email already registered")


def test_register_duplicate_username_is_409(client):
    _register(client, "alice")
    r = _register(client, "alice", email="other@example.com")
    assert_error(r, 409, "username_taken", "Username already taken")


def test_register_invalid_email_is_422_with_field_errors(client):
    r = _register(client, email="not-an-email", password="secret-password-value")
    assert_error(r, 422, "validation_error", "Request validation failed")
    assert [e["field"] for e in r.json()["errors"]] == ["email"]
    assert "secret-password-value" not in r.text  # submitted values are never echoed


def test_register_missing_field_is_422(client):
    r = client.post(f"{API}/register", json={"username": "x", "password": PASSWORD})
    assert r.status_code == 422


def test_register_rejects_html_in_username(client):
    # 3.5: usernames must match [A-Za-z0-9_.-]{3,50} (was: HTML stripped, then accepted)
    r = _register(client, username="<b>bob</b>", email="bob@example.com")
    assert_error(r, 422, "validation_error", "Request validation failed")
    assert [e["field"] for e in r.json()["errors"]] == ["username"]


def test_register_rejects_short_password(client):
    # 3.5 (was *_known_gap): minimum 8 characters
    r = _register(client, password="a" * 7)
    assert_error(r, 422, "validation_error", "Request validation failed")
    assert [e["field"] for e in r.json()["errors"]] == ["password"]
    assert _register(client, password="a" * 8).status_code == 200


# --- login ------------------------------------------------------------------

def test_login_returns_token_pair(client):
    _register(client)
    r = _login(client)
    assert r.status_code == 200
    body = r.json()
    assert set(body) == {"access_token", "refresh_token", "token_type"}
    assert body["token_type"] == "bearer"


def test_login_wrong_password_is_401(client):
    _register(client)
    r = _login(client, password="wrong-password")
    assert_error(r, 401, "invalid_credentials", "Incorrect username or password")


def test_login_unknown_user_is_401_same_message(client):
    r = _login(client, username="nobody")
    assert_error(r, 401, "invalid_credentials", "Incorrect username or password")


def test_login_rate_limit_is_5_per_minute(client):
    _register(client)
    _reset_rate_limits()
    codes = [_login(client, password="wrong-password").status_code for _ in range(6)]
    assert codes == [401] * 5 + [429]
    assert_error(_login(client), 429, "rate_limited", "Too many requests. Please try again later.")


def test_rate_limit_buckets_are_per_path(client, make_user):
    # Fixed in 3.0b (was *_known_gap): other traffic no longer counts toward the
    # /register (3/min) and /login (5/min) limits.
    _, headers = make_user()
    for _ in range(10):
        client.get("/api/v1/journal/entries", headers=headers)
    assert _register(client, "dave").status_code == 200
    assert _login(client, "dave").status_code == 200


def test_register_limit_is_3_per_minute(client):
    codes = [_register(client, f"user{i}").status_code for i in range(4)]
    assert codes == [200, 200, 200, 429]


def test_general_limit_is_60_per_minute(client, make_user):
    _, headers = make_user()
    codes = [client.get("/api/v1/journal/entries", headers=headers).status_code for _ in range(61)]
    assert codes.count(200) == 60 and codes[-1] == 429
    assert _login(client, "nobody").status_code == 401  # auth buckets unaffected


# --- refresh ----------------------------------------------------------------

def test_refresh_returns_new_token_pair(client):
    _register(client)
    tokens = _login(client).json()
    r = client.post(f"{API}/refresh", json={"refresh_token": tokens["refresh_token"]})
    assert r.status_code == 200
    assert set(r.json()) == {"access_token", "refresh_token", "token_type"}


def test_refresh_with_access_token_is_401(client):
    _register(client)
    tokens = _login(client).json()
    r = client.post(f"{API}/refresh", json={"refresh_token": tokens["access_token"]})
    assert_error(r, 401, "invalid_token", "Invalid refresh token")


def test_refresh_with_garbage_is_401(client):
    r = client.post(f"{API}/refresh", json={"refresh_token": "garbage"})
    assert_error(r, 401, "invalid_token", "Invalid refresh token")


def test_refresh_token_revoked_after_rotation(client):
    # Fixed in Phase 5 (was *_known_gap): rotation revokes the old jti in refresh_tokens.
    _register(client)
    old = _login(client).json()["refresh_token"]
    client.post(f"{API}/refresh", json={"refresh_token": old})
    r = client.post(f"{API}/refresh", json={"refresh_token": old})
    assert_error(r, 401, "invalid_token", "Invalid refresh token")


# --- protected routes -------------------------------------------------------

def test_missing_bearer_token_is_403(client):
    # HTTPBearer returns 403 (not 401) when the header is absent, on FastAPI 0.104.
    r = client.get(f"{API}/export-data")
    assert_error(r, 403, "forbidden", "Not authenticated")


def test_invalid_bearer_token_is_401(client):
    r = client.get(f"{API}/export-data", headers={"Authorization": "Bearer garbage"})
    assert_error(r, 401, "unauthorized", "Could not validate credentials")
    assert r.headers["www-authenticate"] == "Bearer"


def test_refresh_token_rejected_as_access_token(client):
    # Fixed in 3.0a (was *_known_gap): get_current_user now requires type == "access".
    _register(client)
    tokens = _login(client).json()
    r = client.get(f"{API}/export-data", headers={"Authorization": f"Bearer {tokens['refresh_token']}"})
    assert_error(r, 401, "unauthorized", "Could not validate credentials")
    ok = client.get(f"{API}/export-data", headers={"Authorization": f"Bearer {tokens['access_token']}"})
    assert ok.status_code == 200


# --- export-data ------------------------------------------------------------

def test_export_data_shape(client, make_user):
    user, headers = make_user()
    client.post("/api/v1/journal/entries", json={"title": "t", "content": "a good day"}, headers=headers)

    r = client.get(f"{API}/export-data", headers=headers)
    assert r.status_code == 200
    assert r.headers["content-disposition"] == "attachment; filename=mood_journal_export.json"
    body = r.json()
    assert set(body) == {"user", "journal_entries", "exported_at", "total_entries"}
    assert body["user"]["id"] == user["id"]
    assert body["total_entries"] == 1
    assert set(body["journal_entries"][0]) == {
        "id", "title", "content", "mood_score", "mood_category", "sentiment_label",
        "dominant_topic", "emotion_distribution", "topics_distribution",
        "analysis_status", "created_at", "updated_at",
    }


def test_export_data_only_contains_own_entries(client, make_user):
    _, alice = make_user()
    _, bob = make_user()
    client.post("/api/v1/journal/entries", json={"content": "alice private"}, headers=alice)
    body = client.get(f"{API}/export-data", headers=bob).json()
    assert body["total_entries"] == 0


# --- delete-account ---------------------------------------------------------

def _delete(client, headers, password=PASSWORD, confirm="DELETE"):
    return client.request("DELETE", f"{API}/delete-account", json={"password": password, "confirm": confirm}, headers=headers)


def test_delete_account_wrong_password_is_401(client, make_user):
    _, headers = make_user()
    r = _delete(client, headers, password="wrong-password")
    assert_error(r, 401, "invalid_credentials", "Incorrect password")


def test_delete_account_wrong_confirm_is_400(client, make_user):
    _, headers = make_user()
    r = _delete(client, headers, confirm="delete")
    assert_error(r, 400, "bad_request", 'Type "DELETE" to confirm account deletion')


def test_delete_account_removes_user_and_entries(client, make_user):
    user, headers = make_user("carol")
    client.post("/api/v1/journal/entries", json={"content": "a good day"}, headers=headers)

    r = _delete(client, headers)
    assert r.status_code == 200
    assert r.json() == {"message": "Account and all data permanently deleted"}

    assert _login(client, "carol").status_code == 401
    assert client.get(f"{API}/export-data", headers=headers).status_code == 401
    # Username is free again
    _reset_rate_limits()
    assert _register(client, "carol").status_code == 200


def test_rate_limiter_evicts_idle_keys():
    from app.main import RateLimitMiddleware
    limiter = RateLimitMiddleware(app=None)
    limiter.requests[("1.1.1.1", "*")] = [100.0]
    limiter.requests[("2.2.2.2", "*")] = [155.0]
    limiter._evict_idle(now=170.0)
    assert list(limiter.requests) == [("2.2.2.2", "*")]
