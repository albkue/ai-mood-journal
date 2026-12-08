"""
AnalysisService: the ONLY code that writes the analysis columns of journal_entries
(mood_score, mood_category, sentiment_label, dominant_topic, emotion_distribution,
topics_distribution, analysis_status, analysis_attempts, next_attempt_at,
analysis_error, analysis_model_version).

Supports ML_MODE=http (separate stateless ml_service + Postgres SKIP LOCKED worker)
and ML_MODE=inprocess (transitional fallback for local dev/characterization tests).
"""
from datetime import datetime, timedelta, timezone
import logging
from typing import List, Optional

from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.analysis.client import MLClient, build_ml_client
from app.core.db import SessionLocal
from app.core.errors import AnalysisNotFailed
from app.core.repository import BaseRepository
from app.journal.models import JournalEntry

logger = logging.getLogger(__name__)

ANALYSIS_FIELDS = (
    "mood_score",
    "mood_category",
    "sentiment_label",
    "dominant_topic",
    "emotion_distribution",
    "topics_distribution",
    "analysis_model_version",
)

MAX_ATTEMPTS = 5
BASE_BACKOFF_SECONDS = 10


class AnalysisService:
    def __init__(self, client: Optional[MLClient] = None):
        self._entries = BaseRepository(JournalEntry)
        self._client_override = client

    def _client(self) -> MLClient:
        if self._client_override is not None:
            return self._client_override
        return build_ml_client()

    def analyze_text(self, text: str) -> dict:
        """Ad-hoc analysis, nothing stored."""
        return self._client().analyze(text)

    def analyze(self, db: Session, entry: JournalEntry) -> dict:
        """Analyze and store. Raises whatever the client raises; nothing is written then."""
        batch = self._client().analyze_batch([entry.content])
        result = batch.results[0]
        self.apply_result(db, entry, result, model_version=batch.model_version)
        db.commit()
        return result

    def apply_result(
        self,
        db: Session,
        entry: JournalEntry,
        result: dict,
        model_version: Optional[str] = None,
    ) -> JournalEntry:
        return self._entries.update(
            db,
            entry,
            {
                "mood_score": result["mood_score"],
                "sentiment_label": result["emotion"],
                "dominant_topic": result.get("dominant_topic"),
                "mood_category": result.get("mood_category"),
                "emotion_distribution": result.get("emotion_distribution"),
                "topics_distribution": result.get("topics_distribution"),
                "analysis_status": "analyzed",
                "analysis_attempts": 0,
                "next_attempt_at": None,
                "analysis_error": None,
                "analysis_model_version": model_version,
            },
        )

    def prepare_retry(self, db: Session, entry: JournalEntry) -> None:
        if entry.analysis_status != "failed":
            raise AnalysisNotFailed()
        self.reset(db, entry)
        db.commit()

    # apply_result / reset / mark_failed / record_attempt_failure only flush; callers own the commit.

    def reset(self, db: Session, entry: JournalEntry) -> JournalEntry:
        """Clear every analysis field so nothing stale survives a failed re-analysis."""
        return self._entries.update(
            db,
            entry,
            {
                **dict.fromkeys(ANALYSIS_FIELDS),
                "analysis_status": "pending",
                "analysis_attempts": 0,
                "next_attempt_at": None,
                "analysis_error": None,
            },
        )

    def mark_failed(self, db: Session, entry: JournalEntry, error: Optional[str] = None) -> JournalEntry:
        return self._entries.update(
            db,
            entry,
            {
                "analysis_status": "failed",
                "next_attempt_at": None,
                "analysis_error": (error or "")[:255] or None,
            },
        )

    def record_attempt_failure(
        self,
        db: Session,
        entry: JournalEntry,
        error_type: str,
        max_attempts: int = MAX_ATTEMPTS,
        now: Optional[datetime] = None,
    ) -> JournalEntry:
        """Increment attempt counter with exponential backoff; mark failed after max_attempts."""
        attempts = (entry.analysis_attempts or 0) + 1
        ts = now or datetime.now(timezone.utc)
        if attempts >= max_attempts:
            return self._entries.update(
                db,
                entry,
                {
                    "analysis_attempts": attempts,
                    "analysis_status": "failed",
                    "next_attempt_at": None,
                    "analysis_error": error_type[:255],
                },
            )
        delay_seconds = BASE_BACKOFF_SECONDS * (2 ** (attempts - 1))
        return self._entries.update(
            db,
            entry,
            {
                "analysis_attempts": attempts,
                "analysis_status": "pending",
                "next_attempt_at": ts + timedelta(seconds=delay_seconds),
                "analysis_error": error_type[:255],
            },
        )

    def claim_pending(
        self,
        db: Session,
        batch_size: int = 10,
        now: Optional[datetime] = None,
    ) -> List[JournalEntry]:
        """Claim a batch of due pending entries using FOR UPDATE SKIP LOCKED (ADR-002)."""
        ts = now or datetime.now(timezone.utc)
        return (
            db.query(JournalEntry)
            .filter(
                JournalEntry.analysis_status == "pending",
                or_(JournalEntry.next_attempt_at.is_(None), JournalEntry.next_attempt_at <= ts),
            )
            .order_by(JournalEntry.id.asc())
            .with_for_update(skip_locked=True)
            .limit(batch_size)
            .all()
        )

    def process_batch(self, db: Session, batch_size: int = 10) -> int:
        """Claim up to batch_size pending entries, call MLClient in batch, and persist."""
        entries = self.claim_pending(db, batch_size=batch_size)
        if not entries:
            return 0

        try:
            batch = self._client().analyze_batch([e.content for e in entries])
            for entry, result in zip(entries, batch.results):
                self.apply_result(db, entry, result, model_version=batch.model_version)
            db.commit()
            logger.info(
                "Analyzed batch",
                extra={"batch_size": len(entries), "model_version": batch.model_version},
            )
            return len(entries)
        except Exception as exc:
            error_type = type(exc).__name__
            for entry in entries:
                self.record_attempt_failure(db, entry, error_type=error_type)
            db.commit()
            logger.warning(
                "ML batch analysis failed",
                extra={"batch_size": len(entries), "error_type": error_type},
            )
            return len(entries)

    def analyze_pending(self, db: Session, user_id: int) -> tuple:
        """Analyze the user's pending/failed entries. Returns (analyzed, failed)."""
        entries: List[JournalEntry] = (
            db.query(JournalEntry)
            .filter(
                JournalEntry.user_id == user_id,
                JournalEntry.analysis_status.in_(["pending", "failed"]),
            )
            .all()
        )
        analyzed = failed = 0
        for entry in entries:
            if self._analyze_or_mark_failed(db, entry):
                analyzed += 1
            else:
                failed += 1
        return analyzed, failed

    def run_job(self, entry_id: int, user_id: int) -> None:
        """Transitional BackgroundTasks body (ML_MODE=inprocess): own session, never raises."""
        db = SessionLocal()
        try:
            entry = (
                db.query(JournalEntry)
                .filter(JournalEntry.id == entry_id, JournalEntry.user_id == user_id)
                .first()
            )
            if entry:
                self._analyze_or_mark_failed(db, entry)
        finally:
            db.close()

    def _analyze_or_mark_failed(self, db: Session, entry: JournalEntry) -> bool:
        try:
            self.analyze(db, entry)
            return True
        except Exception as exc:
            db.rollback()
            self.mark_failed(db, entry, error=type(exc).__name__)
            db.commit()
            # Type only: ML exception messages can contain journal text.
            logger.warning(
                "ML analysis failed",
                extra={"entry_id": entry.id, "error_type": type(exc).__name__},
            )
            return False


analysis_service = AnalysisService()
