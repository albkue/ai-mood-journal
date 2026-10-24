"""Services own transactions (3.6): every write request commits its session exactly once,
so multi-step changes are all-or-nothing. The background analysis job uses its own session
and is not counted here."""
from contextlib import contextmanager

from sqlalchemy import event

from app.core.db import SessionLocal, get_db
from app.core.repository import BaseRepository
from app.journal.models import JournalEntry
from app.main import app
from conftest import PASSWORD

API = "/api/v1"


@contextmanager
def count_request_commits():
    commits = []

    def override():
        db = SessionLocal()
        event.listen(db, "after_commit", lambda s: commits.append(1))
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override
    try:
        yield commits
    finally:
        app.dependency_overrides.pop(get_db, None)


def _entry(client, h, content="a good day"):
    return client.post(f"{API}/journal/entries", json={"content": content}, headers=h).json()["id"]


def test_register_commits_once(client):
    with count_request_commits() as commits:
        r = client.post(f"{API}/auth/register", json={"email": "t@example.com", "username": "txuser", "password": PASSWORD})
    assert r.status_code == 200 and len(commits) == 1


def test_create_entry_commits_once(client, make_user):
    _, h = make_user()
    with count_request_commits() as commits:
        _entry(client, h)
    assert len(commits) == 1


def test_update_content_and_title_commits_once(client, make_user):
    # Previously: reset analysis (commit) + set title (commit) = 2 commits; a failure
    # between them left new content with the old title.
    _, h = make_user()
    eid = _entry(client, h)
    with count_request_commits() as commits:
        r = client.put(f"{API}/journal/entries/{eid}", json={"content": "a sad day", "title": "New"}, headers=h)
    assert r.status_code == 200 and len(commits) == 1
    assert r.json()["title"] == "New" and r.json()["content"] == "a sad day"


def test_delete_entry_commits_once(client, make_user):
    _, h = make_user()
    eid = _entry(client, h)
    with count_request_commits() as commits:
        assert client.delete(f"{API}/journal/entries/{eid}", headers=h).status_code == 200
    assert len(commits) == 1


def test_retry_analysis_commits_once(client, make_user, fake_analyzer):
    _, h = make_user()
    fake_analyzer.fail = True
    eid = _entry(client, h)
    fake_analyzer.fail = False
    with count_request_commits() as commits:
        assert client.post(f"{API}/journal/entries/{eid}/retry-analysis", headers=h).status_code == 200
    assert len(commits) == 1


def test_delete_account_commits_once(client, make_user):
    _, h = make_user()
    _entry(client, h)
    with count_request_commits() as commits:
        r = client.request("DELETE", f"{API}/auth/delete-account", json={"password": PASSWORD, "confirm": "DELETE"}, headers=h)
    assert r.status_code == 200 and len(commits) == 1


def test_failed_validation_commits_nothing(client, make_user):
    _, h = make_user()
    eid = _entry(client, h)
    with count_request_commits() as commits:
        assert client.put(f"{API}/journal/entries/{eid}", json={}, headers=h).status_code == 400
    assert commits == []


def test_repository_never_commits(make_user):
    user, _ = make_user()
    repo = BaseRepository(JournalEntry)
    with SessionLocal() as writer, SessionLocal() as reader:
        entry = repo.create(writer, {"user_id": user["id"], "title": "", "content": "uncommitted"})
        assert entry.id is not None  # flushed, so the id exists
        assert reader.query(JournalEntry).filter_by(id=entry.id).first() is None  # not visible: no commit
        writer.rollback()
    with SessionLocal() as db:
        assert db.query(JournalEntry).filter_by(content="uncommitted").count() == 0
