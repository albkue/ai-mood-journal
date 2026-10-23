"""
Regression test: insights must never leak between users.

The aggregator used to cache results under keys like f"trends_{days}_{len(entries)}",
so two users with the same entry count were served each other's insights.
Uses the process-wide singleton, exactly as the API routers do.
"""
import sys
import os
from datetime import datetime, timedelta

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from services.insights_aggregator import get_insights_aggregator


def _entries(mood_score, emotion, topic, n=3):
    now = datetime.utcnow()
    return [
        {
            "id": i,
            "content": "",
            "mood_score": mood_score,
            "mood_category": None,
            "sentiment_label": emotion,
            "dominant_topic": topic,
            "emotion_distribution": {emotion: 0.9},
            "topics_distribution": {topic: 0.5},
            "created_at": now - timedelta(days=i, hours=i),
        }
        for i in range(n)
    ]


def test_users_with_equal_entry_counts_get_their_own_insights():
    aggregator = get_insights_aggregator()
    user_a = _entries(0.9, "joy", "work")
    user_b = _entries(0.1, "sadness", "family")
    assert len(user_a) == len(user_b)

    calls = [
        lambda e: aggregator.get_trends(e, 30),
        aggregator.get_daily_breakdown,
        lambda e: aggregator.get_streaks(e, 0.5),
        aggregator.get_time_of_day_effects,
        aggregator.get_weekly_patterns,
        aggregator.get_topic_emotion_patterns,
    ]
    for call in calls:
        result_a = call(user_a)  # user A first, so a cache would serve A's result to B
        result_b = call(user_b)
        assert result_a != result_b, f"{call} returned identical insights for different users"

    assert aggregator.get_trends(user_a, 30)["average_mood"] == 0.9
    assert aggregator.get_trends(user_b, 30)["average_mood"] == 0.1
