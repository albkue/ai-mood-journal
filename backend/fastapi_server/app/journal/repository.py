from typing import List, Optional
from sqlalchemy.orm import Session
from app.journal.models import JournalEntry
from app.core.repository import BaseRepository


class JournalRepository(BaseRepository[JournalEntry]):
    def __init__(self):
        super().__init__(JournalEntry)

    def get_by_user(self, db: Session, user_id: int, skip: int = 0, limit: int = 100) -> List[JournalEntry]:
        return db.query(JournalEntry).filter(
            JournalEntry.user_id == user_id
        ).order_by(JournalEntry.created_at.desc()).offset(skip).limit(limit).all()

    def get_by_id_and_user(self, db: Session, entry_id: int, user_id: int) -> Optional[JournalEntry]:
        return db.query(JournalEntry).filter(
            JournalEntry.id == entry_id,
            JournalEntry.user_id == user_id
        ).first()

    def get_analyzed_entries(self, db: Session, user_id: int) -> List[JournalEntry]:
        return db.query(JournalEntry).filter(
            JournalEntry.user_id == user_id,
            JournalEntry.analysis_status == "analyzed"
        ).order_by(JournalEntry.created_at, JournalEntry.id).all()

    def get_pending_entries(self, db: Session, user_id: int) -> List[JournalEntry]:
        return db.query(JournalEntry).filter(
            JournalEntry.user_id == user_id,
            JournalEntry.analysis_status == "pending"
        ).all()

    def create_entry(self, db: Session, user_id: int, title: str, content: str) -> JournalEntry:
        return self.create(db, {
            "user_id": user_id,
            "title": title,
            "content": content,
            "analysis_status": "pending"
        })
