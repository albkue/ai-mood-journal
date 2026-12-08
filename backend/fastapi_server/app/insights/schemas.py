from typing import Dict, List, Optional

from pydantic import BaseModel

from app.journal.schemas import JournalEntry


class MoodInsight(BaseModel):
    total_entries: int
    average_mood: float
    mood_trend: str
    entries: List[JournalEntry]
    emotions_distribution: Optional[Dict[str, int]] = None
    topics_distribution: Optional[Dict[str, float]] = None
    mood_volatility: Optional[float] = None
    best_day: Optional[str] = None
    worst_day: Optional[str] = None
