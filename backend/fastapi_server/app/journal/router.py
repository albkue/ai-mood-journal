from typing import List, Optional
from fastapi import APIRouter, Depends, BackgroundTasks, Query
from fastapi.responses import JSONResponse, StreamingResponse
from sqlalchemy.orm import Session
from app.journal import export, schemas
from app.auth.models import User
from app.core.db import get_db
from app.core.security import get_current_active_user
from app.core.errors import AnalysisNotFailed, BadRequest, EntryNotFound
from app.analysis.service import analysis_service
from app.journal.service import JournalService

router = APIRouter(prefix="/journal", tags=["journal"])
journal_service = JournalService()


@router.post("/entries", response_model=schemas.JournalEntry)
def create_entry(
    entry: schemas.JournalEntryCreate,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Create a new journal entry. ML analysis runs in background."""
    from app.shared.sanitization import sanitize_string, sanitize_content
    
    title = sanitize_string(entry.title, max_length=200) if entry.title else ""
    content = sanitize_content(entry.content)
    
    if not content:
        raise BadRequest("Content cannot be empty")
    
    new_entry = journal_service.create_entry(db, current_user, title, content)
    
    # Schedule ML analysis as background task
    background_tasks.add_task(analysis_service.run_job, new_entry.id, current_user.id)
    
    return new_entry


@router.get("/entries", response_model=List[schemas.JournalEntry])
def get_entries(
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Get all journal entries for current user."""
    return journal_service.get_entries(db, current_user, skip, limit)


@router.get("/entries/{entry_id}", response_model=schemas.JournalEntry)
def get_entry(
    entry_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Get a specific journal entry."""
    return journal_service.get_entry(db, current_user, entry_id)


@router.put("/entries/{entry_id}", response_model=schemas.JournalEntry)
def update_entry(
    entry_id: int,
    entry_update: schemas.JournalEntryUpdate,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Update a journal entry. Re-triggers ML analysis if content changes."""
    from app.shared.sanitization import sanitize_string, sanitize_content
    
    if entry_update.content is None and entry_update.title is None:
        raise BadRequest("Content or title is required")
    
    title = sanitize_string(entry_update.title, max_length=200) if entry_update.title else None
    content = sanitize_content(entry_update.content) if entry_update.content else None
    
    updated_entry = journal_service.update_entry(
        db, current_user, entry_id,
        content, title
    )
    # Re-trigger ML analysis if content changed
    if content is not None:
        background_tasks.add_task(analysis_service.run_job, updated_entry.id, current_user.id)
    return updated_entry


@router.delete("/entries/{entry_id}")
def delete_entry(
    entry_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Delete a journal entry."""
    journal_service.delete_entry(db, current_user, entry_id)
    return {"message": "Entry deleted successfully"}


@router.get("/insights", response_model=schemas.MoodInsight)
def get_insights(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Get mood insights for current user."""
    return journal_service.get_insights(db, current_user)


@router.post("/entries/{entry_id}/retry-analysis")
def retry_analysis(
    entry_id: int,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Retry ML analysis for a failed entry."""
    from app.journal.repository import JournalRepository
    journal_repo = JournalRepository()
    entry = journal_repo.get_by_id_and_user(db, entry_id, current_user.id)
    if not entry:
        raise EntryNotFound()
    if entry.analysis_status != "failed":
        raise AnalysisNotFailed()
    
    # Reset to pending and retry
    analysis_service.reset(db, entry)
    background_tasks.add_task(analysis_service.run_job, entry_id, current_user.id)
    
    return {"message": "Analysis retry scheduled"}


@router.get("/entries/export/json")
def export_entries_json(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Export all journal entries as JSON file."""
    entries = journal_service.list_for_export(db, current_user)
    return JSONResponse(
        content=export.entries_json_export(current_user, entries),
        media_type="application/json",
        headers={"Content-Disposition": "attachment; filename=journal_entries.json"}
    )


@router.get("/entries/export/csv")
def export_entries_csv(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Export all journal entries as CSV file."""
    entries = journal_service.list_for_export(db, current_user)
    return StreamingResponse(
        iter([export.entries_csv(entries)]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=journal_entries.csv"}
    )
