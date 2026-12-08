from datetime import datetime, timezone
from sqlalchemy import Column, DateTime, Float, ForeignKey, Index, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import relationship
from app.core.db import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class JournalEntry(Base):
    __tablename__ = "journal_entries"
    __table_args__ = (
        Index("ix_journal_entries_user_created", "user_id", "created_at"),
    )

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    title = Column(String, default="", nullable=False)
    content = Column(Text, nullable=False)
    mood_score = Column(Float, nullable=True)
    mood_category = Column(String, nullable=True)  # great | good | okay | low | rough
    sentiment_label = Column(String, nullable=True)  # Top emotion (for quick queries)
    dominant_topic = Column(String, nullable=True)  # Top topic (for quick queries)
    emotion_distribution = Column(JSONB, nullable=True)  # {"joy": 0.6, "excitement": 0.2}
    topics_distribution = Column(JSONB, nullable=True)  # {"topic_7_time": 0.15, "topic_2_like": 0.12}
    analysis_status = Column(String, default="pending", nullable=False)  # pending | analyzed | failed
    analysis_attempts = Column(Integer, default=0, nullable=False)
    next_attempt_at = Column(DateTime(timezone=True), nullable=True)
    analysis_error = Column(String(255), nullable=True)
    analysis_model_version = Column(String(128), nullable=True)
    created_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False)

    owner = relationship("User", back_populates="journal_entries")
