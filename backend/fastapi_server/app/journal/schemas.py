from pydantic import BaseModel, Field
from datetime import datetime
from typing import Optional, List, Dict


class JournalEntryBase(BaseModel):
    title: Optional[str] = ""
    content: str


TITLE_MAX, CONTENT_MAX = 200, 50_000


class JournalEntryCreate(JournalEntryBase):
    # Over-long input is a 422 (it used to be truncated silently). Empty/HTML-only content
    # is still rejected after sanitizing, with 400.
    title: Optional[str] = Field(default="", max_length=TITLE_MAX)
    content: str = Field(max_length=CONTENT_MAX)
    mood_rating: Optional[int] = None


class JournalEntryUpdate(BaseModel):
    title: Optional[str] = Field(default=None, max_length=TITLE_MAX)
    content: Optional[str] = Field(default=None, max_length=CONTENT_MAX)


class JournalEntry(JournalEntryBase):
    id: int
    user_id: int
    mood_score: Optional[float] = None
    mood_category: Optional[str] = None
    sentiment_label: Optional[str] = None
    dominant_topic: Optional[str] = None
    emotion_distribution: Optional[Dict[str, float]] = None
    topics_distribution: Optional[Dict[str, float]] = None
    analysis_status: str = "pending"
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True
