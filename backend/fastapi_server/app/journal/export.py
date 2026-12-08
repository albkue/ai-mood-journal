"""
Journal exports. One serializer, three historical output formats kept byte-compatible:

- account export  (/auth/export-data):          all fields, analysis label as "sentiment_label"
- entries JSON    (/journal/entries/export/json): no analysis_status, label as "emotion"
- entries CSV     (/journal/entries/export/csv):  flat columns, label as "emotion"

Timestamps keep the existing str(datetime) format ("YYYY-MM-DD HH:MM:SS.ffffff").
"""
import csv
import io
from datetime import datetime
from typing import Iterable, List, Sequence

from app.auth.models import User
from app.journal.models import JournalEntry

ACCOUNT_FIELDS = (
    "id", "title", "content", "mood_score", "mood_category", "sentiment_label",
    "dominant_topic", "emotion_distribution", "topics_distribution", "analysis_status",
    "created_at", "updated_at",
)
ENTRIES_JSON_FIELDS = (
    "id", "title", "content", "mood_score", "mood_category", "emotion", "dominant_topic",
    "emotion_distribution", "topics_distribution", "created_at", "updated_at",
)
CSV_FIELDS = (
    "id", "title", "content", "mood_score", "mood_category", "emotion", "dominant_topic",
    "created_at", "updated_at",
)

_ALIASES = {"emotion": "sentiment_label"}  # export name -> model attribute
_TIMESTAMPS = {"created_at", "updated_at"}


def entry_to_dict(entry: JournalEntry, fields: Sequence[str]) -> dict:
    out = {}
    for name in fields:
        value = getattr(entry, _ALIASES.get(name, name))
        out[name] = str(value) if name in _TIMESTAMPS else value
    return out


def account_export(user: User, entries: List[JournalEntry]) -> dict:
    return {
        "user": {
            "id": user.id,
            "email": user.email,
            "username": user.username,
            "created_at": str(user.created_at),
        },
        "journal_entries": [entry_to_dict(e, ACCOUNT_FIELDS) for e in entries],
        "exported_at": str(datetime.utcnow()),
        "total_entries": len(entries),
    }


def entries_json_export(user: User, entries: List[JournalEntry]) -> dict:
    return {
        "user_id": user.id,
        "username": user.username,
        "entries": [entry_to_dict(e, ENTRIES_JSON_FIELDS) for e in entries],
        "exported_at": str(datetime.utcnow()),
        "total": len(entries),
    }


def entries_csv(entries: Iterable[JournalEntry]) -> str:
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(CSV_FIELDS)
    for e in entries:
        # csv writes None as "" and datetimes via str(), matching the previous output
        writer.writerow([getattr(e, _ALIASES.get(name, name)) for name in CSV_FIELDS])
    return output.getvalue()
