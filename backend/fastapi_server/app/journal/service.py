from typing import List
from sqlalchemy.orm import Session
from app.journal import schemas
from app.auth.models import User
from app.journal.models import JournalEntry
from app.core.errors import EntryNotFound
from app.analysis.service import analysis_service
from app.journal.repository import JournalRepository


class JournalService:
    def __init__(self):
        self.journal_repo = JournalRepository()

    def create_entry(self, db: Session, user: User, title: str, content: str) -> schemas.JournalEntry:
        entry = self.journal_repo.create_entry(db, user.id, title, content)
        db.commit()
        return entry

    def get_entries(self, db: Session, user: User, skip: int = 0, limit: int = 100) -> List[schemas.JournalEntry]:
        return self.journal_repo.get_by_user(db, user.id, skip, limit)

    # ponytail: exports silently stop at 10k entries (unchanged behaviour); stream if users get there.
    EXPORT_LIMIT = 10_000

    def list_for_export(self, db: Session, user: User) -> List[JournalEntry]:
        return self.journal_repo.get_by_user(db, user.id, limit=self.EXPORT_LIMIT)

    def list_analyzed(self, db: Session, user: User) -> List[JournalEntry]:
        """Analyzed entries, oldest first (insights depend on a stable order)."""
        return self.journal_repo.get_analyzed_entries(db, user.id)

    def get_entry(self, db: Session, user: User, entry_id: int) -> schemas.JournalEntry:
        entry = self.journal_repo.get_by_id_and_user(db, entry_id, user.id)
        if not entry:
            raise EntryNotFound()
        return entry

    def update_entry(self, db: Session, user: User, entry_id: int, content: str = None, title: str = None) -> schemas.JournalEntry:
        entry = self.journal_repo.get_by_id_and_user(db, entry_id, user.id)
        if not entry:
            raise EntryNotFound()
        
        # One transaction: content, analysis reset and title are saved together or not at all.
        if content is not None:
            entry.content = content
            analysis_service.reset(db, entry)  # clears every analysis field, status pending
        if title is not None:
            entry.title = title
        db.commit()
        return entry

    def delete_entry(self, db: Session, user: User, entry_id: int) -> bool:
        entry = self.journal_repo.get_by_id_and_user(db, entry_id, user.id)
        if not entry:
            raise EntryNotFound()
        self.journal_repo.delete(db, entry_id)
        db.commit()
        return True

    def delete_all_for_user(self, db: Session, user: User) -> None:
        """Part of account deletion: the caller commits."""
        db.query(JournalEntry).filter(JournalEntry.user_id == user.id).delete()
