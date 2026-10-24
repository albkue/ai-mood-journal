from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from pydantic import BaseModel, Field

from app.auth.models import User
from app.core.db import get_db
from app.core.security import get_current_active_user
from app.journal.service import JournalService

from app.analysis.service import analysis_service  # also puts ml/ on sys.path


router = APIRouter(prefix="/ml", tags=["machine_learning"])

journal_service = JournalService()


class AnalyzeRequest(BaseModel):
    text: str = Field(min_length=1, max_length=10_000)  # bounds CPU per request


class AnalyzeResponse(BaseModel):
    emotion: str
    confidence: float
    mood_score: float
    dominant_topic: str
    topic_confidence: float


# --- Per-entry analysis endpoints ---

@router.post("/analyze", response_model=AnalyzeResponse)
def analyze_text(
    request: AnalyzeRequest,
    current_user: User = Depends(get_current_active_user)
):
    """Analyze text and return emotion and topic predictions (no DB save)"""
    return AnalyzeResponse(**analysis_service.analyze_text(request.text))


@router.post("/entries/{entry_id}/analyze")
def analyze_entry(
    entry_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Manually trigger analysis for a specific entry"""
    entry = journal_service.get_entry(db, current_user, entry_id)  # raises EntryNotFound
    
    result = analysis_service.analyze(db, entry)

    return {
        "entry_id": entry.id,
        "emotion": result['emotion'],
        "mood_score": result['mood_score'],
        "mood_category": result.get('mood_category'),
        "dominant_topic": result.get('dominant_topic'),
        "emotion_distribution": result.get('emotion_distribution'),
        "topics_distribution": result.get('topics_distribution'),
        "analysis_status": entry.analysis_status
    }


@router.post("/entries/analyze-all")
def analyze_all_entries(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Analyze all pending/failed entries for the current user"""
    analyzed_count, failed_count = analysis_service.analyze_pending(db, current_user.id)

    return {
        "message": f"Analyzed {analyzed_count} entries, {failed_count} failed",
        "analyzed_count": analyzed_count,
        "failed_count": failed_count
    }
