"""/insights/* canonical routes, deprecated aliases, and deterministic trends (3.4)."""
import pytest

API = "/api/v1"
ALIASES = [
    ("/insights/summary", "/ml/insights"),
    ("/insights/daily", "/ml/daily-insights"),
    ("/insights/streaks", "/ml/streaks"),
    ("/insights/time-of-day", "/ml/time-of-day"),
    ("/insights/weekly", "/ml/weekly-patterns"),
    ("/insights/topics", "/ml/topic-patterns"),
]


def _entries(client, h, *contents):
    for c in contents:
        assert client.post(f"{API}/journal/entries", json={"content": c}, headers=h).status_code == 200


@pytest.mark.parametrize("new, old", ALIASES)
def test_alias_returns_same_body_and_is_marked_deprecated(client, make_user, new, old):
    _, h = make_user()
    _entries(client, h, "a good day", "a sad day")
    r_new, r_old = client.get(API + new, headers=h), client.get(API + old, headers=h)
    assert r_new.status_code == r_old.status_code == 200
    assert r_new.json() == r_old.json()
    assert r_old.headers["deprecation"] == "true"
    assert "deprecation" not in r_new.headers


def test_explanation_alias(client, make_user):
    _, h = make_user()
    _entries(client, h, "a good day")
    eid = client.get(f"{API}/journal/entries", headers=h).json()[0]["id"]
    new = client.get(f"{API}/insights/entries/{eid}/explanation", headers=h)
    old = client.get(f"{API}/ml/entries/{eid}/explanation", headers=h)
    assert new.json() == old.json() and old.headers["deprecation"] == "true"


def test_journal_insights_is_deprecated_alias(client, make_user):
    _, h = make_user()
    r = client.get(f"{API}/journal/insights", headers=h)
    assert r.status_code == 200 and r.headers["deprecation"] == "true"


def test_insights_require_auth(client):
    assert client.get(f"{API}/insights/summary").status_code == 403


@pytest.mark.parametrize("order, ml_trend, legacy_trend", [
    (("a good day", "a good day", "a sad day", "a sad day"), "declining", "Declining"),
    (("a sad day", "a sad day", "a good day", "a good day"), "improving", "Improving"),
])
def test_trends_follow_creation_order(client, make_user, order, ml_trend, legacy_trend):
    # Fixed in 3.4: analyzed entries are read oldest-first, so trends are deterministic.
    _, h = make_user()
    _entries(client, h, *order)
    for _ in range(3):
        assert client.get(f"{API}/insights/summary", headers=h).json()["mood_trend"] == ml_trend
        assert client.get(f"{API}/journal/insights", headers=h).json()["mood_trend"] == legacy_trend
