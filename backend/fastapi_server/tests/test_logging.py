"""Structured logging contract (app/core/logging.py). Journal content must never be logged."""
import json
import logging

from fastapi.testclient import TestClient
from sqlalchemy.exc import StatementError

from app.core.logging import JsonFormatter
from app.database import engine
from app.main import app
from app.routers import journal as journal_router

SECRET_TEXT = "zebra-unicorn-private-diary-line"
FMT = JsonFormatter()


def _lines(caplog):
    return [json.loads(FMT.format(r)) for r in caplog.records]


def _all_output(caplog):
    return "\n".join(FMT.format(r) for r in caplog.records)


def test_access_log_line_per_request(client, make_user, caplog):
    user, h = make_user()
    caplog.clear()
    with caplog.at_level(logging.INFO):
        r = client.get("/api/v1/journal/entries?secret=querystring", headers=h)
    access = [l for l in _lines(caplog) if l["logger"] == "app.access"]
    assert len(access) == 1
    line = access[0]
    assert line["msg"] == "request"
    assert (line["method"], line["path"], line["status"]) == ("GET", "/api/v1/journal/entries", 200)
    assert line["request_id"] == r.headers["x-request-id"]
    assert line["user_id"] == user["id"]
    assert isinstance(line["duration_ms"], float)
    assert "querystring" not in json.dumps(line)


def test_rate_limited_requests_are_logged(client, caplog):
    for _ in range(3):
        client.post("/api/v1/auth/register", json={})  # 422s still count toward the 3/min limit
    with caplog.at_level(logging.INFO):
        client.post("/api/v1/auth/register", json={})
    assert [l["status"] for l in _lines(caplog) if l["logger"] == "app.access"] == [429]


def test_journal_content_never_logged_on_ml_failure(client, make_user, fake_analyzer, caplog, monkeypatch):
    _, h = make_user()

    def leaky(text):
        raise RuntimeError(f"model choked on: {text}")  # worst case: exception embeds the text

    monkeypatch.setattr(fake_analyzer, "analyze", leaky)
    with caplog.at_level(logging.DEBUG):
        r = client.post("/api/v1/journal/entries", json={"title": SECRET_TEXT, "content": SECRET_TEXT}, headers=h)
    assert r.status_code == 200
    warning = [l for l in _lines(caplog) if l["msg"] == "ML analysis failed"]
    assert warning and warning[0]["error_type"] == "RuntimeError"
    assert SECRET_TEXT not in _all_output(caplog)


def test_journal_content_never_logged_on_unhandled_db_error(make_user, caplog, monkeypatch):
    _, h = make_user()

    def db_fails(db, user, title, content):
        raise StatementError("insert failed", "INSERT ...", {"content": content}, Exception("boom"),
                             hide_parameters=engine.hide_parameters)

    monkeypatch.setattr(journal_router.journal_service, "create_entry", db_fails)
    with caplog.at_level(logging.DEBUG), TestClient(app, raise_server_exceptions=False) as c:
        r = c.post("/api/v1/journal/entries", json={"content": SECRET_TEXT}, headers=h)
    assert r.status_code == 500
    assert any(l.get("exc_type") == "StatementError" for l in _lines(caplog))
    assert SECRET_TEXT not in _all_output(caplog)


def test_engine_hides_sql_parameters():
    assert engine.hide_parameters is True


def test_formatter_emits_single_line_json_with_extras():
    record = logging.makeLogRecord({"name": "x", "levelname": "INFO", "msg": "hi %s", "args": ("there",), "entry_id": 7})
    out = FMT.format(record)
    assert "\n" not in out
    data = json.loads(out)
    assert (data["msg"], data["entry_id"], data["level"]) == ("hi there", 7, "INFO")


def test_exception_messages_are_never_logged(caplog):
    try:
        try:
            raise ValueError(f"inner {SECRET_TEXT}")
        except ValueError as inner:
            raise RuntimeError(f"outer {SECRET_TEXT}") from inner
    except RuntimeError:
        with caplog.at_level(logging.ERROR):
            logging.getLogger("test").exception("analysis crashed")
    out = _all_output(caplog)
    assert SECRET_TEXT not in out
    line = _lines(caplog)[-1]
    assert line["exc_type"] == "RuntimeError"
    assert "ValueError (message omitted)" in line["exc"]
    assert "test_logging.py" in line["exc"]  # frames are kept


def test_sync_ml_route_failure_does_not_log_text(make_user, fake_analyzer, caplog, monkeypatch):
    _, h = make_user()

    def leaky(text):
        raise RuntimeError(f"model choked on: {text}")

    monkeypatch.setattr(fake_analyzer, "analyze", leaky)
    with caplog.at_level(logging.DEBUG), TestClient(app, raise_server_exceptions=False) as c:
        r = c.post("/api/v1/ml/analyze", json={"text": SECRET_TEXT}, headers=h)
    assert r.status_code == 500
    assert any(l.get("exc_type") == "RuntimeError" for l in _lines(caplog))
    assert SECRET_TEXT not in _all_output(caplog)
