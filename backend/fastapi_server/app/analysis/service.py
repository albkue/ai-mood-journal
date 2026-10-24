"""
AnalysisService: the ONLY code that writes the analysis columns of journal_entries
(mood_score, mood_category, sentiment_label, dominant_topic, emotion_distribution,
topics_distribution, analysis_status). Inference runs in-process for now (ML_MODE=inprocess);
Phase 4 swaps the analyzer for an HTTP client and the background task for a worker.
"""
import logging
import os
import sys
from typing import List

from sqlalchemy.orm import Session

from app.core.db import SessionLocal
from app.core.errors import AnalysisNotFailed
from app.core.repository import BaseRepository
from app.journal.models import JournalEntry

# ponytail: in-process ML import via sys.path; removed when ml_service exists (Phase 4).
for _p in [
    os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "..", "ml")),  # local dev
    "/ml",  # Docker mount
    os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "ml")),
]:
    if os.path.exists(_p) and _p not in sys.path:
        sys.path.insert(0, _p)
        break

import services.entry_analyzer as entry_analyzer_module  # noqa: E402

logger = logging.getLogger(__name__)

ANALYSIS_FIELDS = (
    "mood_score", "mood_category", "sentiment_label", "dominant_topic",
    "emotion_distribution", "topics_distribution",
)


class AnalysisService:
    def __init__(self):
        self._entries = BaseRepository(JournalEntry)

    @staticmethod
    def _analyzer():
        return entry_analyzer_module.get_entry_analyzer()

    def analyze_text(self, text: str) -> dict:
        """Ad-hoc analysis, nothing stored."""
        return self._analyzer().analyze(text)

    def analyze(self, db: Session, entry: JournalEntry) -> dict:
        """Analyze and store. Raises whatever the analyzer raises; nothing is written then."""
        result = self._analyzer().analyze(entry.content)
        self.apply_result(db, entry, result)
        db.commit()
        return result

    def apply_result(self, db: Session, entry: JournalEntry, result: dict) -> JournalEntry:
        return self._entries.update(db, entry, {
            "mood_score": result["mood_score"],
            "sentiment_label": result["emotion"],
            "dominant_topic": result.get("dominant_topic"),
            "mood_category": result.get("mood_category"),
            "emotion_distribution": result.get("emotion_distribution"),
            "topics_distribution": result.get("topics_distribution"),
            "analysis_status": "analyzed",
        })

    def prepare_retry(self, db: Session, entry: JournalEntry) -> None:
        if entry.analysis_status != "failed":
            raise AnalysisNotFailed()
        self.reset(db, entry)
        db.commit()

    # apply_result / reset / mark_failed only flush; callers own the commit.

    def reset(self, db: Session, entry: JournalEntry) -> JournalEntry:
        """Clear every analysis field so nothing stale survives a failed re-analysis."""
        return self._entries.update(db, entry, {**dict.fromkeys(ANALYSIS_FIELDS), "analysis_status": "pending"})

    def mark_failed(self, db: Session, entry: JournalEntry) -> JournalEntry:
        return self._entries.update(db, entry, {"analysis_status": "failed"})

    def analyze_pending(self, db: Session, user_id: int) -> tuple:
        """Synchronously analyze the user's pending/failed entries. Returns (analyzed, failed)."""
        entries: List[JournalEntry] = db.query(JournalEntry).filter(
            JournalEntry.user_id == user_id,
            JournalEntry.analysis_status.in_(["pending", "failed"]),
        ).all()
        analyzed = failed = 0
        for entry in entries:
            if self._analyze_or_mark_failed(db, entry):
                analyzed += 1
            else:
                failed += 1
        return analyzed, failed

    def run_job(self, entry_id: int, user_id: int) -> None:
        """Background task body: own session, never raises."""
        db = SessionLocal()
        try:
            entry = db.query(JournalEntry).filter(
                JournalEntry.id == entry_id, JournalEntry.user_id == user_id
            ).first()
            if entry:
                self._analyze_or_mark_failed(db, entry)
        finally:
            db.close()

    def _analyze_or_mark_failed(self, db: Session, entry: JournalEntry) -> bool:
        try:
            self.analyze(db, entry)
            return True
        except Exception as e:
            db.rollback()
            self.mark_failed(db, entry)
            db.commit()
            # Type only: ML exception messages can contain journal text.
            logger.warning("ML analysis failed", extra={"entry_id": entry.id, "error_type": type(e).__name__})
            return False


analysis_service = AnalysisService()
