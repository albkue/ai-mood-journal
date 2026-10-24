from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session
from app.auth import schemas
from app.auth.models import User
from app.core.db import get_db
from app.core.security import get_current_active_user
from app.core.errors import BadRequest, InvalidCredentials
from app.auth.service import AuthService
from app.journal import export
from app.journal.service import JournalService

router = APIRouter(prefix="/auth", tags=["authentication"])
auth_service = AuthService()
journal_service = JournalService()


class LoginRequest(BaseModel):
    username: str
    password: str


@router.post("/register", response_model=schemas.User)
def register(user: schemas.UserCreate, db: Session = Depends(get_db)):
    from app.shared.sanitization import sanitize_string, validate_email
    
    # Sanitize inputs
    user.username = sanitize_string(user.username, max_length=50)
    if not validate_email(user.email):
        raise BadRequest("Invalid email format")
    
    return auth_service.register(db, user)


@router.post("/login", response_model=schemas.Token)
async def login(
    login_data: LoginRequest,
    db: Session = Depends(get_db)
):
    return auth_service.authenticate(db, login_data.username, login_data.password)


class RefreshRequest(BaseModel):
    refresh_token: str


@router.post("/refresh", response_model=schemas.Token)
async def refresh_token(
    refresh_data: RefreshRequest,
    db: Session = Depends(get_db)
):
    """Get new access token using refresh token"""
    return auth_service.refresh_access_token(db, refresh_data.refresh_token)


@router.get("/export-data")
def export_user_data(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """
    Export all user data as JSON (GDPR right to data portability).
    Returns user profile + all journal entries.
    """
    entries = journal_service.list_for_export(db, current_user)
    return JSONResponse(
        content=export.account_export(current_user, entries),
        media_type="application/json",
        headers={"Content-Disposition": "attachment; filename=mood_journal_export.json"}
    )


class DeleteAccountRequest(BaseModel):
    password: str
    confirm: str  # Must type "DELETE" to confirm


@router.delete("/delete-account")
def delete_account(
    request: DeleteAccountRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """
    Permanently delete user account and all associated data.
    Requires password confirmation and typing "DELETE" to confirm.
    """
    from app.core.security import verify_password
    
    # Verify password
    if not verify_password(request.password, current_user.hashed_password):
        raise InvalidCredentials("Incorrect password")
    
    # Verify confirmation
    if request.confirm != "DELETE":
        raise BadRequest('Type "DELETE" to confirm account deletion')
    
    # Delete all journal entries
    from app.journal.models import JournalEntry
    db.query(JournalEntry).filter(
        JournalEntry.user_id == current_user.id
    ).delete()
    
    # Delete user
    db.delete(current_user)
    db.commit()
    
    return {"message": "Account and all data permanently deleted"}
