"""Harness smoke tests: DB, auth, background analysis via the fake, and per-test isolation."""


def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"status": "healthy"}


def test_create_entry_is_analyzed_by_fake(client, make_user, fake_analyzer):
    _, headers = make_user()
    r = client.post("/api/v1/journal/entries", json={"title": "t", "content": "a good day"}, headers=headers)
    assert r.status_code == 200, r.text
    assert r.json()["analysis_status"] == "pending"

    # TestClient runs BackgroundTasks before returning, so analysis is done here.
    entry = client.get(f"/api/v1/journal/entries/{r.json()['id']}", headers=headers).json()
    assert entry["analysis_status"] == "analyzed"
    assert entry["sentiment_label"] == "joy"
    assert fake_analyzer.calls == 1


def test_state_is_clean_between_tests(client, make_user):
    _, headers = make_user()
    assert client.get("/api/v1/journal/entries", headers=headers).json() == []
