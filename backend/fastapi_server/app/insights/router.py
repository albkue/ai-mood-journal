"""
Insights endpoints. Canonical paths live under /insights. The original /ml/* and
/journal/insights paths stay as deprecated aliases (same handlers, `Deprecation: true`
header) until the Flutter app migrates (Phase 7).
"""
from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.orm import Session

from app.auth.models import User
from app.core.db import get_db
from app.core.security import get_current_active_user
from app.insights import schemas
from app.insights.service import insights_service


def _deprecated(response: Response):
    response.headers["Deprecation"] = "true"


router = APIRouter(prefix="/insights", tags=["insights"])
legacy_ml = APIRouter(prefix="/ml", tags=["machine_learning"], deprecated=True, dependencies=[Depends(_deprecated)])
legacy_journal = APIRouter(prefix="/journal", tags=["journal"], deprecated=True, dependencies=[Depends(_deprecated)])


@router.get("/summary")
@legacy_ml.get("/insights")
def summary(
    days: int = Query(default=30, ge=1, le=365),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Mood summary for a period (default: 30 days)."""
    return insights_service.summary(db, current_user, days)


@router.get("/daily")
@legacy_ml.get("/daily-insights")
def daily(db: Session = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    """Daily mood breakdown with emotions and topics per day."""
    return insights_service.daily(db, current_user)


@router.get("/streaks")
@legacy_ml.get("/streaks")
def streaks(
    good_threshold: float = Query(default=0.5, ge=0.0, le=1.0),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    """Mood streaks (consecutive good days)."""
    return insights_service.streaks(db, current_user, good_threshold)


@router.get("/time-of-day")
@legacy_ml.get("/time-of-day")
def time_of_day(db: Session = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    """Mood by time of day (morning/afternoon/evening/night)."""
    return insights_service.time_of_day(db, current_user)


@router.get("/weekly")
@legacy_ml.get("/weekly-patterns")
def weekly(db: Session = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    """Mood by day of week (weekday vs weekend)."""
    return insights_service.weekly(db, current_user)


@router.get("/topics")
@legacy_ml.get("/topic-patterns")
def topics(db: Session = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    """Topic-emotion correlation patterns."""
    return insights_service.topics(db, current_user)


@router.get("/entries/{entry_id}/explanation")
@legacy_ml.get("/entries/{entry_id}/explanation")
def explanation(entry_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    """Why an entry got its emotion prediction."""
    return insights_service.explanation(db, current_user, entry_id)


@legacy_journal.get("/insights", response_model=schemas.MoodInsight)
def legacy_journal_summary(db: Session = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    """Deprecated: use /insights/summary."""
    return insights_service.legacy_summary(db, current_user)
