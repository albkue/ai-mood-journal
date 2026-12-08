"""
Shared test fixtures.

Tests run against a real Postgres (JSON columns and constraints behave differently on SQLite):
  local: docker compose --profile test up -d db-test   (port 5434)
  CI:    GitHub Actions postgres service (env overrides below)
ML is replaced by a deterministic fake so tests never load models or call external APIs.
"""
import os
from collections import defaultdict
from itertools import count

# Must be set before `app` is imported: the engine and the in-process ML read env at import.
os.environ["ENV"] = "test"
os.environ.setdefault("DB_HOST", "localhost")
os.environ.setdefault("DB_PORT", "5434")
os.environ.setdefault("DB_USER", "postgres")
os.environ.setdefault("DB_PASSWORD", "postgres")
os.environ.setdefault("DB_NAME", "mood_journal_test")
os.environ["EMOTION_PREDICTOR_TYPE"] = "keyword"
os.environ["TOPIC_MODELER_TYPE"] = "gensim"
os.environ["ALLOW_EXTERNAL_LLM"] = "false"

import pathlib

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.analysis.client import InProcessMLClient
from app.core.db import engine
from app.main import app

InProcessMLClient._ensure_ml_path()
import services.entry_analyzer as entry_analyzer_module  # noqa: E402

PASSWORD = "correct-horse-battery"


class FakeAnalyzer:
    """Deterministic stand-in for EntryAnalyzer. Mood follows the word 'sad'."""

    def __init__(self):
        self.calls = 0
        self.fail = False  # set True to simulate an ML failure

    def analyze(self, text: str) -> dict:
        self.calls += 1
        if self.fail:
            raise RuntimeError("simulated ML failure")
        sad = "sad" in text.lower()
        emotion = "sadness" if sad else "joy"
        return {
            "emotion": emotion,
            "confidence": 0.9,
            "mood_score": 0.2 if sad else 0.8,
            "mood_category": "low" if sad else "great",
            "dominant_topic": "topic_1_family" if sad else "topic_0_work",
            "topic_confidence": 0.5,
            "emotion_distribution": {emotion: 0.9},
            "topics_distribution": {"topic_1_family" if sad else "topic_0_work": 0.5},
        }

    analyze_with_details = analyze


def _reset_rate_limits():
    """The in-memory rate limiter would 429 a test suite that registers many users."""
    layer = app.middleware_stack
    while layer is not None:
        requests = getattr(layer, "requests", None)
        if isinstance(requests, defaultdict):
            requests.clear()
        layer = getattr(layer, "app", None)


@pytest.fixture(scope="session", autouse=True)
def migrated_db():
    """Rebuild the test schema from Alembic migrations, so CI proves they work on an empty DB."""
    assert os.environ["DB_NAME"].endswith("_test"), "refusing to reset a non-test database"
    with engine.begin() as conn:
        conn.execute(text("DROP SCHEMA public CASCADE; CREATE SCHEMA public"))
    root = pathlib.Path(__file__).resolve().parents[1]
    cfg = Config(str(root / "alembic.ini"))
    cfg.set_main_option("script_location", str(root / "migrations"))
    command.upgrade(cfg, "head")


@pytest.fixture(scope="session")
def client(migrated_db):
    with TestClient(app) as c:
        yield c


@pytest.fixture(autouse=True)
def fake_analyzer(monkeypatch):
    fake = FakeAnalyzer()
    # AnalysisService resolves the analyzer per call, so one patch covers every path.
    monkeypatch.setattr(entry_analyzer_module, "_analyzer", fake)
    return fake


@pytest.fixture(autouse=True)
def clean_state():
    _reset_rate_limits()
    yield
    with engine.begin() as conn:
        conn.execute(text("TRUNCATE refresh_tokens, journal_entries, users RESTART IDENTITY CASCADE"))


_seq = count(1)


@pytest.fixture
def make_user(client):
    """Register + log in a fresh user; returns (user_json, auth_headers)."""

    def _make(username: str = None):
        username = username or f"user{next(_seq)}"
        r = client.post(
            "/api/v1/auth/register",
            json={"email": f"{username}@example.com", "username": username, "password": PASSWORD},
        )
        assert r.status_code == 200, r.text
        tokens = client.post(
            "/api/v1/auth/login", json={"username": username, "password": PASSWORD}
        ).json()
        _reset_rate_limits()
        return r.json(), {"Authorization": f"Bearer {tokens['access_token']}"}

    return _make


def assert_error(r, status: int, code: str, detail: str):
    """Every non-2xx response uses the envelope from app/core/errors.py."""
    assert r.status_code == status, r.text
    body = r.json()
    assert set(body) == {"detail", "code", "request_id", "errors"}, body
    assert (body["code"], body["detail"]) == (code, detail)
    assert isinstance(body["errors"], list)
    assert body["request_id"] and body["request_id"] == r.headers["x-request-id"]
