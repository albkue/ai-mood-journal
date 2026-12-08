"""
Characterization tests for /api/v1/journal and /api/v1/ml: pin CURRENT status codes and
response shapes. Values that depend on the clock (time-of-day buckets, weekdays, dates)
are checked by shape only. Tests named `*_known_gap` document behaviour planned to change.

Flutter currently calls only: GET /journal/entries, POST /journal/entries (200 or 201),
GET /ml/insights, GET /ml/daily-insights (all expect 200).
"""
import csv
import io

from conftest import assert_error

J = "/api/v1/journal"
ML = "/api/v1/ml"

ENTRY_KEYS = {
    "id", "user_id", "title", "content", "mood_score", "mood_category", "sentiment_label",
    "dominant_topic", "emotion_distribution", "topics_distribution", "analysis_status",
    "created_at", "updated_at",
}


def _create(client, headers, content="a good day", title="t"):
    r = client.post(f"{J}/entries", json={"title": title, "content": content}, headers=headers)
    assert r.status_code == 200, r.text
    return r.json()


# --- create -----------------------------------------------------------------

def test_create_returns_200_pending_entry(client, make_user):
    _, h = make_user()
    r = client.post(f"{J}/entries", json={"title": "Day", "content": "a good day"}, headers=h)
    assert r.status_code == 200  # Flutter accepts 200 or 201
    body = r.json()
    assert set(body) == ENTRY_KEYS
    assert body["analysis_status"] == "pending"
    assert body["title"] == "Day"


def test_create_empty_content_is_400(client, make_user):
    _, h = make_user()
    r = client.post(f"{J}/entries", json={"content": ""}, headers=h)
    assert_error(r, 400, "bad_request", "Content cannot be empty")


def test_create_html_only_content_is_400_after_sanitizing(client, make_user):
    _, h = make_user()
    r = client.post(f"{J}/entries", json={"content": "<b></b>"}, headers=h)
    assert r.status_code == 400


def test_create_strips_html_tags_from_content(client, make_user):
    _, h = make_user()
    assert _create(client, h, content="<script>x</script>hello <b>world</b>")["content"] == "xhello world"


def test_create_missing_content_is_422(client, make_user):
    _, h = make_user()
    assert client.post(f"{J}/entries", json={"title": "t"}, headers=h).status_code == 422


def test_create_marks_failed_when_ml_raises(client, make_user, fake_analyzer):
    _, h = make_user()
    fake_analyzer.fail = True
    entry = _create(client, h)
    assert client.get(f"{J}/entries/{entry['id']}", headers=h).json()["analysis_status"] == "failed"


# --- read -------------------------------------------------------------------

def test_list_is_newest_first(client, make_user):
    _, h = make_user()
    first = _create(client, h, "one")
    second = _create(client, h, "two")
    r = client.get(f"{J}/entries", headers=h)
    assert r.status_code == 200
    assert [e["id"] for e in r.json()] == [second["id"], first["id"]]


def test_list_skip_and_limit(client, make_user):
    _, h = make_user()
    for i in range(3):
        _create(client, h, f"entry {i}")
    assert len(client.get(f"{J}/entries?skip=1&limit=1", headers=h).json()) == 1
    # 3.5: limit is capped at 100 (was unbounded)
    assert client.get(f"{J}/entries?limit=100", headers=h).status_code == 200
    assert client.get(f"{J}/entries?limit=101", headers=h).status_code == 422
    assert client.get(f"{J}/entries?skip=-1", headers=h).status_code == 422


def test_get_missing_entry_is_404(client, make_user):
    _, h = make_user()
    r = client.get(f"{J}/entries/999", headers=h)
    assert_error(r, 404, "entry_not_found", "Entry not found")


def test_entries_are_isolated_between_users(client, make_user):
    _, alice = make_user()
    _, bob = make_user()
    entry = _create(client, alice, "alice private")
    eid = entry["id"]

    assert client.get(f"{J}/entries", headers=bob).json() == []
    assert client.get(f"{J}/entries/{eid}", headers=bob).status_code == 404
    assert client.put(f"{J}/entries/{eid}", json={"title": "x"}, headers=bob).status_code == 404
    assert client.delete(f"{J}/entries/{eid}", headers=bob).status_code == 404
    assert client.post(f"{J}/entries/{eid}/retry-analysis", headers=bob).status_code == 404
    assert client.post(f"{ML}/entries/{eid}/analyze", headers=bob).status_code == 404
    assert client.get(f"{ML}/entries/{eid}/explanation", headers=bob).status_code == 404
    # Alice's entry is untouched
    assert client.get(f"{J}/entries/{eid}", headers=alice).json()["title"] == "t"


# --- update -----------------------------------------------------------------

def test_update_requires_title_or_content(client, make_user):
    _, h = make_user()
    eid = _create(client, h)["id"]
    r = client.put(f"{J}/entries/{eid}", json={}, headers=h)
    assert_error(r, 400, "bad_request", "Content or title is required")


def test_update_title_only_keeps_analysis(client, make_user, fake_analyzer):
    _, h = make_user()
    eid = _create(client, h)["id"]
    r = client.put(f"{J}/entries/{eid}", json={"title": "New"}, headers=h)
    assert r.status_code == 200
    assert r.json()["title"] == "New"
    assert r.json()["analysis_status"] == "analyzed"
    assert fake_analyzer.calls == 1


def test_update_content_reanalyzes(client, make_user, fake_analyzer):
    _, h = make_user()
    eid = _create(client, h, "a good day")["id"]
    r = client.put(f"{J}/entries/{eid}", json={"content": "a sad day"}, headers=h)
    assert r.status_code == 200
    assert r.json()["analysis_status"] == "pending"
    entry = client.get(f"{J}/entries/{eid}", headers=h).json()
    assert entry["sentiment_label"] == "sadness"
    assert fake_analyzer.calls == 2


def test_update_content_clears_all_analysis_when_reanalysis_fails(client, make_user, fake_analyzer):
    # Fixed in 3.2 (was *_known_gap): AnalysisService.reset clears every analysis field.
    _, h = make_user()
    eid = _create(client, h, "a good day")["id"]
    fake_analyzer.fail = True
    client.put(f"{J}/entries/{eid}", json={"content": "changed"}, headers=h)
    entry = client.get(f"{J}/entries/{eid}", headers=h).json()
    assert entry["analysis_status"] == "failed"
    for field in ("mood_score", "mood_category", "sentiment_label", "dominant_topic",
                  "emotion_distribution", "topics_distribution"):
        assert entry[field] is None, field


# --- delete -----------------------------------------------------------------

def test_delete_returns_200_message(client, make_user):
    _, h = make_user()
    eid = _create(client, h)["id"]
    r = client.delete(f"{J}/entries/{eid}", headers=h)
    assert r.status_code == 200
    assert r.json() == {"message": "Entry deleted successfully"}
    assert client.get(f"{J}/entries/{eid}", headers=h).status_code == 404


def test_delete_missing_is_404(client, make_user):
    _, h = make_user()
    assert client.delete(f"{J}/entries/999", headers=h).status_code == 404


# --- retry-analysis ---------------------------------------------------------

def test_retry_analysis_requires_failed_state(client, make_user):
    _, h = make_user()
    eid = _create(client, h)["id"]
    r = client.post(f"{J}/entries/{eid}/retry-analysis", headers=h)
    assert_error(r, 400, "analysis_not_failed", "Entry is not in failed state")


def test_retry_analysis_reanalyzes_failed_entry(client, make_user, fake_analyzer):
    _, h = make_user()
    fake_analyzer.fail = True
    eid = _create(client, h)["id"]
    fake_analyzer.fail = False
    r = client.post(f"{J}/entries/{eid}/retry-analysis", headers=h)
    assert r.status_code == 200
    assert r.json() == {"message": "Analysis retry scheduled"}
    assert client.get(f"{J}/entries/{eid}", headers=h).json()["analysis_status"] == "analyzed"


# --- exports ----------------------------------------------------------------

def test_export_json_shape(client, make_user):
    user, h = make_user()
    _create(client, h)
    r = client.get(f"{J}/entries/export/json", headers=h)
    assert r.status_code == 200
    assert r.headers["content-disposition"] == "attachment; filename=journal_entries.json"
    body = r.json()
    assert set(body) == {"user_id", "username", "entries", "exported_at", "total"}
    assert body["user_id"] == user["id"]
    assert body["total"] == 1
    # Field name differs from /auth/export-data ("emotion" vs "sentiment_label")
    assert set(body["entries"][0]) == {
        "id", "title", "content", "mood_score", "mood_category", "emotion", "dominant_topic",
        "emotion_distribution", "topics_distribution", "created_at", "updated_at",
    }


def test_export_csv_shape(client, make_user):
    _, h = make_user()
    _create(client, h, content="line, with comma")
    r = client.get(f"{J}/entries/export/csv", headers=h)
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/csv")
    assert r.headers["content-disposition"] == "attachment; filename=journal_entries.csv"
    rows = list(csv.reader(io.StringIO(r.text)))
    assert rows[0] == ["id", "title", "content", "mood_score", "mood_category", "emotion",
                       "dominant_topic", "created_at", "updated_at"]
    assert rows[1][2] == "line, with comma"
    assert len(rows) == 2


# --- insights ---------------------------------------------------------------

def test_journal_insights_empty(client, make_user):
    _, h = make_user()
    r = client.get(f"{J}/insights", headers=h)
    assert r.status_code == 200
    assert r.json() == {
        "total_entries": 0, "average_mood": 0.0, "mood_trend": "No data", "entries": [],
        "emotions_distribution": None, "topics_distribution": None,
        "mood_volatility": None, "best_day": None, "worst_day": None,
    }


def test_journal_insights_shape(client, make_user):
    _, h = make_user()
    _create(client, h, "a good day")
    _create(client, h, "a sad day")
    body = client.get(f"{J}/insights", headers=h).json()
    assert body["total_entries"] == 2
    assert body["average_mood"] == 0.5
    assert len(body["entries"]) == 2
    assert set(body["entries"][0]) == ENTRY_KEYS
    # 3.4: entries are oldest-first, so newest (sad, 0.2) < oldest (good, 0.8)
    assert body["mood_trend"] == "Declining"


def test_ml_insights_shape(client, make_user):
    _, h = make_user()
    _create(client, h, "a good day")
    _create(client, h, "a sad day")
    r = client.get(f"{ML}/insights", headers=h)
    assert r.status_code == 200
    body = r.json()
    assert set(body) == {
        "total_entries", "average_mood", "mood_trend", "mood_volatility", "best_day",
        "worst_day", "emotions_distribution", "topics_distribution", "period_days",
    }
    assert body["total_entries"] == 2
    assert body["average_mood"] == 0.5
    assert body["emotions_distribution"] == {"joy": 1, "sadness": 1}
    assert body["period_days"] == 30


def test_ml_insights_days_validation(client, make_user):
    _, h = make_user()
    assert client.get(f"{ML}/insights?days=0", headers=h).status_code == 422
    assert client.get(f"{ML}/insights?days=366", headers=h).status_code == 422
    assert client.get(f"{ML}/insights?days=7", headers=h).json()["period_days"] == 7


def test_ml_insights_are_per_user_with_equal_entry_counts(client, make_user):
    # HTTP-level regression for the Phase 0 cross-user cache leak.
    _, alice = make_user()
    _, bob = make_user()
    for _ in range(2):
        _create(client, alice, "a good day")
        _create(client, bob, "a sad day")
    assert client.get(f"{ML}/insights", headers=alice).json()["average_mood"] == 0.8
    assert client.get(f"{ML}/insights", headers=bob).json()["average_mood"] == 0.2


def test_ml_daily_insights_shape(client, make_user):
    _, h = make_user()
    _create(client, h)
    body = client.get(f"{ML}/daily-insights", headers=h).json()
    assert set(body) == {"daily_insights", "total_days", "total_entries"}
    assert set(body["daily_insights"][0]) == {"date", "entries_count", "average_mood", "emotions", "dominant_topic"}


def test_ml_streaks_shape(client, make_user):
    _, h = make_user()
    _create(client, h)
    body = client.get(f"{ML}/streaks", headers=h).json()
    assert set(body) == {"current_streak", "longest_streak", "good_days", "total_days", "good_day_percentage"}
    assert client.get(f"{ML}/streaks?good_threshold=2", headers=h).status_code == 422


def test_ml_time_of_day_shape(client, make_user):
    _, h = make_user()
    _create(client, h)
    body = client.get(f"{ML}/time-of-day", headers=h).json()
    assert set(body) == {"morning", "afternoon", "evening", "night"}
    assert set(body["night"]) == {"avg_mood", "count", "dominant_emotion"}


def test_ml_weekly_patterns_shape(client, make_user):
    _, h = make_user()
    _create(client, h)
    body = client.get(f"{ML}/weekly-patterns", headers=h).json()
    assert set(body) == {"weekday_avg", "weekend_avg", "by_day", "best_day_of_week", "worst_day_of_week"}
    assert len(body["by_day"]) == 7


def test_ml_topic_patterns_shape(client, make_user):
    _, h = make_user()
    _create(client, h)
    _create(client, h)
    body = client.get(f"{ML}/topic-patterns", headers=h).json()
    assert set(body) == {"patterns", "strongest_pattern", "total_entries_analyzed"}
    assert set(body["patterns"][0]) == {
        "topic", "topic_label", "entry_count", "avg_mood", "dominant_emotion", "emotion_breakdown",
        "explanation", "pattern_strength", "dominant_emotion_percentage",
    }


def test_ml_entry_explanation_shape(client, make_user):
    _, h = make_user()
    eid = _create(client, h)["id"]
    r = client.get(f"{ML}/entries/{eid}/explanation", headers=h)
    assert r.status_code == 200
    assert set(r.json()) == {"entry_id", "emotion", "dominant_topic", "explanation"}


# --- ml analysis ------------------------------------------------------------

def test_ml_analyze_text(client, make_user):
    _, h = make_user()
    r = client.post(f"{ML}/analyze", json={"text": "hello"}, headers=h)
    assert r.status_code == 200
    assert r.json() == {"emotion": "joy", "confidence": 0.9, "mood_score": 0.8,
                        "dominant_topic": "topic_0_work", "topic_confidence": 0.5}


def test_ml_analyze_entry(client, make_user):
    _, h = make_user()
    eid = _create(client, h)["id"]
    r = client.post(f"{ML}/entries/{eid}/analyze", headers=h)
    assert r.status_code == 200
    assert set(r.json()) == {
        "entry_id", "emotion", "mood_score", "mood_category", "dominant_topic",
        "emotion_distribution", "topics_distribution", "analysis_status",
    }


def test_ml_analyze_entry_failure_is_500_and_leaves_entry_unchanged(make_user, fake_analyzer):
    from fastapi.testclient import TestClient
    from app.main import app
    _, h = make_user()
    with TestClient(app, raise_server_exceptions=False) as c:
        eid = c.post(f"{J}/entries", json={"content": "a good day"}, headers=h).json()["id"]
        fake_analyzer.fail = True
        r = c.post(f"{ML}/entries/{eid}/analyze", headers=h)
        assert r.status_code == 500
        assert c.get(f"{J}/entries/{eid}", headers=h).json()["sentiment_label"] == "joy"


def test_ml_analyze_all_counts_failures(client, make_user, fake_analyzer):
    _, h = make_user()
    fake_analyzer.fail = True
    _create(client, h)
    _create(client, h)
    r = client.post(f"{ML}/entries/analyze-all", headers=h)
    assert r.json() == {"message": "Analyzed 0 entries, 2 failed", "analyzed_count": 0, "failed_count": 2}


def test_ml_analyze_all_processes_failed_entries(client, make_user, fake_analyzer):
    _, h = make_user()
    fake_analyzer.fail = True
    _create(client, h)
    _create(client, h)
    fake_analyzer.fail = False
    r = client.post(f"{ML}/entries/analyze-all", headers=h)
    assert r.status_code == 200
    assert r.json() == {"message": "Analyzed 2 entries, 0 failed", "analyzed_count": 2, "failed_count": 0}
