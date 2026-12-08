"""
Contract tests (InProcessMLClient vs HttpMLClient parity against ml_service)
and Postgres SKIP LOCKED worker + backoff tests (ADR-001, ADR-002).
"""
from datetime import datetime, timedelta, timezone
import httpx
import pytest

from app.analysis.client import (
    BatchAnalysisResult,
    HttpMLClient,
    InProcessMLClient,
    MLBadResponse,
    REQUIRED_RESULT_KEYS,
)
from app.analysis.service import AnalysisService
from app.analysis.worker import run_once
from app.core.db import SessionLocal
from app.core.errors import MLUnavailable
from app.journal.models import JournalEntry


def _make_mock_ml_transport(results_fn, status_sequence=None, expected_token=None):
    calls = {"count": 0}
    seq = list(status_sequence or [])

    def handler(request: httpx.Request) -> httpx.Response:
        calls["count"] += 1
        if expected_token and request.headers.get("X-Internal-Token") != expected_token:
            return httpx.Response(401, json={"detail": "Invalid internal token"})
        if seq:
            code = seq.pop(0)
            if code != 200:
                return httpx.Response(code, json={"detail": "error"})
        import json

        payload = json.loads(request.content.decode())
        texts = payload["texts"]
        return httpx.Response(
            200,
            json={
                "model_version": "emotion=bert@1;topic=gensim@1",
                "results": [results_fn(t) for t in texts],
            },
        )

    return httpx.MockTransport(handler), calls


def test_http_and_inprocess_client_contract_parity(fake_analyzer):
    """Both MLClient implementations must return identical required keys & value types."""
    inproc = InProcessMLClient(model_version="inprocess@1")
    transport, _ = _make_mock_ml_transport(fake_analyzer.analyze, expected_token="tok-123")
    http_client = HttpMLClient(
        base_url="http://ml-service:8001",
        internal_token="tok-123",
        transport=transport,
    )

    texts = ["I am happy today", "I feel sad today"]
    res_inproc = inproc.analyze_batch(texts)
    res_http = http_client.analyze_batch(texts)

    assert len(res_inproc.results) == len(res_http.results) == 2
    for a, b in zip(res_inproc.results, res_http.results):
        assert REQUIRED_RESULT_KEYS.issubset(a.keys())
        assert REQUIRED_RESULT_KEYS.issubset(b.keys())
        assert a == b
    assert res_http.model_version == "emotion=bert@1;topic=gensim@1"


def test_http_client_retries_503_then_succeeds(fake_analyzer):
    transport, calls = _make_mock_ml_transport(
        fake_analyzer.analyze, status_sequence=[503, 503, 200]
    )
    client = HttpMLClient(
        base_url="http://ml-service:8001",
        max_retries=2,
        transport=transport,
    )
    batch = client.analyze_batch(["good morning"])
    assert calls["count"] == 3
    assert batch.results[0]["emotion"] == "joy"


def test_http_client_raises_ml_unavailable_after_retries(fake_analyzer):
    transport, calls = _make_mock_ml_transport(
        fake_analyzer.analyze, status_sequence=[503, 503, 503]
    )
    client = HttpMLClient(
        base_url="http://ml-service:8001",
        max_retries=2,
        transport=transport,
    )
    with pytest.raises(MLUnavailable):
        client.analyze_batch(["hello"])
    assert calls["count"] == 3


def test_http_client_rejects_bad_response():
    def bad_handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"model_version": "v1", "results": [{"emotion": "joy"}]})

    client = HttpMLClient(
        base_url="http://ml-service:8001",
        transport=httpx.MockTransport(bad_handler),
    )
    with pytest.raises(MLBadResponse):
        client.analyze_batch(["hello"])


def test_worker_claims_pending_and_stamps_model_version(make_user, fake_analyzer):
    user, _headers = make_user()
    db = SessionLocal()
    try:
        e1 = JournalEntry(user_id=user["id"], title="t1", content="happy day", analysis_status="pending")
        e2 = JournalEntry(user_id=user["id"], title="t2", content="sad day", analysis_status="pending")
        db.add_all([e1, e2])
        db.commit()
        ids = [e1.id, e2.id]
    finally:
        db.close()

    transport, _ = _make_mock_ml_transport(fake_analyzer.analyze)
    svc = AnalysisService(
        client=HttpMLClient(base_url="http://ml-service:8001", transport=transport)
    )
    processed = run_once(service=svc, batch_size=10)
    assert processed == 2

    db = SessionLocal()
    try:
        rows = db.query(JournalEntry).filter(JournalEntry.id.in_(ids)).order_by(JournalEntry.id).all()
        assert [r.analysis_status for r in rows] == ["analyzed", "analyzed"]
        assert [r.sentiment_label for r in rows] == ["joy", "sadness"]
        assert all(r.analysis_model_version == "emotion=bert@1;topic=gensim@1" for r in rows)
        assert all(r.analysis_attempts == 0 for r in rows)
    finally:
        db.close()


def test_worker_exponential_backoff_and_failed_after_5_attempts(make_user):
    user, _headers = make_user()
    db = SessionLocal()
    try:
        entry = JournalEntry(user_id=user["id"], title="t", content="retry me", analysis_status="pending")
        db.add(entry)
        db.commit()
        entry_id = entry.id
    finally:
        db.close()

    class _FailingClient:
        def analyze(self, text: str):
            raise MLUnavailable()

        def analyze_batch(self, texts):
            raise MLUnavailable()

    svc = AnalysisService(client=_FailingClient())

    # Attempts 1..4 keep status pending with future next_attempt_at
    for expected_attempt in range(1, 5):
        db = SessionLocal()
        try:
            # Make entry due immediately for deterministic test
            row = db.query(JournalEntry).filter(JournalEntry.id == entry_id).first()
            row.next_attempt_at = datetime.now(timezone.utc) - timedelta(seconds=1)
            db.commit()
            assert svc.process_batch(db, batch_size=10) == 1
            db.refresh(row)
            assert row.analysis_status == "pending"
            assert row.analysis_attempts == expected_attempt
            assert row.next_attempt_at is not None
            assert row.analysis_error == "MLUnavailable"
        finally:
            db.close()

    # 5th attempt transitions to failed
    db = SessionLocal()
    try:
        row = db.query(JournalEntry).filter(JournalEntry.id == entry_id).first()
        row.next_attempt_at = datetime.now(timezone.utc) - timedelta(seconds=1)
        db.commit()
        assert svc.process_batch(db, batch_size=10) == 1
        db.refresh(row)
        assert row.analysis_status == "failed"
        assert row.analysis_attempts == 5
        assert row.next_attempt_at is None
        assert row.analysis_error == "MLUnavailable"
    finally:
        db.close()


def test_skip_locked_prevents_double_claim(make_user):
    """Two concurrent DB sessions calling claim_pending must not claim the same row."""
    user, _headers = make_user()
    db_setup = SessionLocal()
    try:
        e1 = JournalEntry(user_id=user["id"], title="a", content="one", analysis_status="pending")
        e2 = JournalEntry(user_id=user["id"], title="b", content="two", analysis_status="pending")
        db_setup.add_all([e1, e2])
        db_setup.commit()
    finally:
        db_setup.close()

    svc = AnalysisService()
    s1 = SessionLocal()
    s2 = SessionLocal()
    try:
        claimed1 = svc.claim_pending(s1, batch_size=1)
        claimed2 = svc.claim_pending(s2, batch_size=1)
        assert len(claimed1) == 1
        assert len(claimed2) == 1
        assert claimed1[0].id != claimed2[0].id
    finally:
        s1.rollback()
        s2.rollback()
        s1.close()
        s2.close()
