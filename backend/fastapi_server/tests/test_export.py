"""Unit tests for app/journal/export.py (no DB)."""
from datetime import datetime
from types import SimpleNamespace

from app.journal.export import CSV_FIELDS, ENTRIES_JSON_FIELDS, entries_csv, entry_to_dict

TS = datetime(2026, 1, 2, 3, 4, 5, 678901)
ENTRY = SimpleNamespace(
    id=1, title="t", content="a, b", mood_score=None, mood_category=None, sentiment_label="joy",
    dominant_topic=None, emotion_distribution=None, topics_distribution=None,
    analysis_status="analyzed", created_at=TS, updated_at=TS,
)


def test_emotion_alias_and_timestamp_format():
    d = entry_to_dict(ENTRY, ENTRIES_JSON_FIELDS)
    assert d["emotion"] == "joy" and "sentiment_label" not in d
    assert d["created_at"] == "2026-01-02 03:04:05.678901"


def test_csv_header_none_and_quoting():
    lines = entries_csv([ENTRY]).splitlines()
    assert lines[0] == ",".join(CSV_FIELDS)
    assert lines[1] == '1,t,"a, b",,,joy,,2026-01-02 03:04:05.678901,2026-01-02 03:04:05.678901'
