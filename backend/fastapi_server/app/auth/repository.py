from datetime import datetime, timezone
from typing import Optional
from sqlalchemy.orm import Session
from app.auth.models import RefreshToken, User
from app.core.repository import BaseRepository


class UserRepository(BaseRepository[User]):
    def __init__(self):
        super().__init__(User)

    def get_by_email(self, db: Session, email: str) -> Optional[User]:
        return db.query(User).filter(User.email == email).first()

    def get_by_username(self, db: Session, username: str) -> Optional[User]:
        return db.query(User).filter(User.username == username).first()

    def create_user(self, db: Session, email: str, username: str, hashed_password: str) -> User:
        return self.create(
            db,
            {
                "email": email,
                "username": username,
                "hashed_password": hashed_password,
            },
        )


class RefreshTokenRepository:
    """Stores issued refresh token jtis so rotated/deleted tokens cannot be replayed."""

    def add(self, db: Session, jti: str, user_id: int, expires_at: datetime) -> RefreshToken:
        record = RefreshToken(jti=jti, user_id=user_id, expires_at=expires_at)
        db.add(record)
        db.flush()
        return record

    def get_active(self, db: Session, jti: str) -> Optional[RefreshToken]:
        return (
            db.query(RefreshToken)
            .filter(RefreshToken.jti == jti, RefreshToken.revoked_at.is_(None))
            .first()
        )

    def revoke(self, db: Session, token: RefreshToken) -> None:
        token.revoked_at = datetime.now(timezone.utc)
        db.flush()

    def revoke_all_for_user(self, db: Session, user_id: int) -> None:
        now = datetime.now(timezone.utc)
        (
            db.query(RefreshToken)
            .filter(RefreshToken.user_id == user_id, RefreshToken.revoked_at.is_(None))
            .update({"revoked_at": now}, synchronize_session=False)
        )
        db.flush()
