"""
InsightsService: per-user statistics over analyzed entries. Pure computation in
aggregator.py; this layer only loads the user's entries (oldest first) via JournalService.
"""
from typing import List

from sqlalchemy.orm import Session

from app.auth.models import User
from app.insights import schemas
from app.insights.aggregator import get_insights_aggregator
from app.journal.models import JournalEntry
from app.journal.service import JournalService


def _to_dicts(entries: List[JournalEntry]) -> List[dict]:
    return [
        {
            "id": e.id,
            "mood_score": e.mood_score,
            "mood_category": e.mood_category,
            "sentiment_label": e.sentiment_label,
            "dominant_topic": e.dominant_topic,
            "emotion_distribution": e.emotion_distribution,
            "topics_distribution": e.topics_distribution,
            "created_at": e.created_at,
        }
        for e in entries
    ]


class InsightsService:
    def __init__(self):
        self.journal = JournalService()
        self.aggregator = get_insights_aggregator()

    def _entries(self, db: Session, user: User) -> List[JournalEntry]:
        return self.journal.list_analyzed(db, user)

    def summary(self, db: Session, user: User, days: int) -> dict:
        entries = self._entries(db, user)
        trends = self.aggregator.get_trends(_to_dicts(entries), days)
        return {
            "total_entries": len(entries),  # all analyzed entries, not only the period (unchanged)
            "average_mood": trends["average_mood"],
            "mood_trend": trends["mood_trend"],
            "mood_volatility": trends["mood_volatility"],
            "best_day": trends["best_day"],
            "worst_day": trends["worst_day"],
            "emotions_distribution": trends["emotions_distribution"],
            "topics_distribution": trends["topics_distribution"],
            "period_days": trends["period_days"],
        }

    def daily(self, db: Session, user: User) -> dict:
        return self.aggregator.get_daily_breakdown(_to_dicts(self._entries(db, user)))

    def streaks(self, db: Session, user: User, good_threshold: float) -> dict:
        return self.aggregator.get_streaks(_to_dicts(self._entries(db, user)), good_threshold)

    def time_of_day(self, db: Session, user: User) -> dict:
        return self.aggregator.get_time_of_day_effects(_to_dicts(self._entries(db, user)))

    def weekly(self, db: Session, user: User) -> dict:
        return self.aggregator.get_weekly_patterns(_to_dicts(self._entries(db, user)))

    def topics(self, db: Session, user: User) -> dict:
        return self.aggregator.get_topic_emotion_patterns(_to_dicts(self._entries(db, user)))

    def explanation(self, db: Session, user: User, entry_id: int) -> dict:
        entry = self.journal.get_entry(db, user, entry_id)  # raises EntryNotFound
        text = self.aggregator.get_entry_explanation(
            {"dominant_topic": entry.dominant_topic, "sentiment_label": entry.sentiment_label},
            _to_dicts(self._entries(db, user)),
        )
        return {
            "entry_id": entry.id,
            "emotion": entry.sentiment_label,
            "dominant_topic": entry.dominant_topic,
            "explanation": text,
        }

    def legacy_summary(self, db: Session, user: User) -> schemas.MoodInsight:
        """Old /journal/insights shape. Trend compares newest vs oldest analyzed entry."""
        entries = self._entries(db, user)
        if not entries:
            return schemas.MoodInsight(total_entries=0, average_mood=0.0, mood_trend="No data", entries=[])

        average_mood = sum(e.mood_score for e in entries) / len(entries)
        if len(entries) >= 2:
            newest, oldest = entries[-1].mood_score, entries[0].mood_score
            trend = "Improving" if newest > oldest else "Declining" if newest < oldest else "Stable"
        else:
            trend = "Insufficient data"
        return schemas.MoodInsight(
            total_entries=len(entries), average_mood=round(average_mood, 2), mood_trend=trend, entries=entries
        )


insights_service = InsightsService()
