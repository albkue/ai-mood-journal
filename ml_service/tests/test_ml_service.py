import pytest
from fastapi.testclient import TestClient

from app.config import Settings, get_settings
from app.main import app, set_analyzer_for_tests


class _FakeAnalyzer:
    def analyze(self, text: str) -> dict:
        sad = "sad" in text.lower()
        emotion = "sadness" if sad else "joy"
        return {
            "emotion": emotion,
            "confidence": 0.91,
            "mood_score": 0.2 if sad else 0.84,
            "mood_category": "low" if sad else "great",
            "dominant_topic": "topic_1_family" if sad else "topic_0_work",
            "topic_confidence": 0.45,
            "emotion_distribution": {emotion: 0.91},
            "topics_distribution": {"topic_1_family" if sad else "topic_0_work": 0.45},
        }


@pytest.fixture(autouse=True)
def _reset_state():
    set_analyzer_for_tests(_FakeAnalyzer())
    app.dependency_overrides.clear()
    yield
    set_analyzer_for_tests(None)
    app.dependency_overrides.clear()


def test_health_and_ready():
    client = TestClient(app)
    assert client.get("/health").json() == {"status": "healthy"}
    r = client.get("/ready")
    assert r.status_code == 200
    assert r.json()["status"] == "ready"
    assert "model_version" in r.json()


def test_ready_returns_503_when_models_not_loaded():
    set_analyzer_for_tests(None)
    client = TestClient(app)
    assert client.get("/ready").status_code == 503


def test_internal_token_enforced_when_configured():
    settings = Settings(env="test", internal_token="super-secret-internal-token-123")
    app.dependency_overrides[get_settings] = lambda: settings
    client = TestClient(app)

    assert client.post("/v1/analyze", json={"text": "happy day"}).status_code == 401
    assert (
        client.post(
            "/v1/analyze",
            json={"text": "happy day"},
            headers={"X-Internal-Token": "wrong"},
        ).status_code
        == 401
    )
    ok = client.post(
        "/v1/analyze",
        json={"text": "happy day"},
        headers={"X-Internal-Token": "super-secret-internal-token-123"},
    )
    assert ok.status_code == 200
    body = ok.json()
    assert body["emotion"] == "joy"
    assert body["model_version"] == settings.model_version


def test_batch_analyze_and_models_contract():
    client = TestClient(app)
    m = client.get("/v1/models")
    assert m.status_code == 200
    assert {"emotion", "topic", "model_version"} <= set(m.json())

    r = client.post("/v1/analyze/batch", json={"texts": ["great day", "feeling sad"]})
    assert r.status_code == 200
    data = r.json()
    assert "model_version" in data
    assert len(data["results"]) == 2
    assert data["results"][0]["emotion"] == "joy"
    assert data["results"][1]["emotion"] == "sadness"


def test_batch_validation_rejects_empty_or_oversized():
    client = TestClient(app)
    assert client.post("/v1/analyze/batch", json={"texts": []}).status_code == 422
    assert client.post("/v1/analyze/batch", json={"texts": [""]}).status_code == 422
    assert client.post("/v1/analyze/batch", json={"texts": ["a"] * 33}).status_code == 422


def test_prod_requires_internal_token():
    with pytest.raises(ValueError, match="INTERNAL_TOKEN"):
        Settings(env="prod", internal_token="")
