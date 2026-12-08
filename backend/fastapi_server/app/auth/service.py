from datetime import timedelta
from sqlalchemy.orm import Session
from app.auth import schemas
from app.core.security import (
    ACCESS_TOKEN_EXPIRE_MINUTES,
    create_access_token,
    create_refresh_token_with_meta,
    get_password_hash,
    verify_password,
    verify_token_type,
)
from app.core.errors import BadRequest, EmailTaken, InvalidCredentials, InvalidToken, UsernameTaken
from app.journal.service import JournalService
from app.auth.repository import RefreshTokenRepository, UserRepository


class AuthService:
    def __init__(self):
        self.user_repo = UserRepository()
        self.token_repo = RefreshTokenRepository()

    def register(self, db: Session, user_data: schemas.UserCreate) -> schemas.User:
        if self.user_repo.get_by_email(db, user_data.email):
            raise EmailTaken()

        if self.user_repo.get_by_username(db, user_data.username):
            raise UsernameTaken()

        hashed_password = get_password_hash(user_data.password)
        user = self.user_repo.create_user(
            db,
            email=user_data.email,
            username=user_data.username,
            hashed_password=hashed_password,
        )
        db.commit()
        return user

    def delete_account(self, db: Session, user, password: str, confirm: str) -> None:
        """Delete the user, revoke refresh tokens, and delete entries in one transaction."""
        if not verify_password(password, user.hashed_password):
            raise InvalidCredentials("Incorrect password")
        if confirm != "DELETE":
            raise BadRequest('Type "DELETE" to confirm account deletion')
        self.token_repo.revoke_all_for_user(db, user.id)
        JournalService().delete_all_for_user(db, user)
        self.user_repo.delete(db, user.id)
        db.commit()

    def authenticate(self, db: Session, username: str, password: str) -> schemas.Token:
        user = self.user_repo.get_by_username(db, username)
        if not user or not verify_password(password, user.hashed_password):
            raise InvalidCredentials()

        access_token = create_access_token(
            data={"sub": user.username},
            expires_delta=timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES),
        )
        refresh_token, jti, expires_at = create_refresh_token_with_meta(data={"sub": user.username})
        self.token_repo.add(db, jti=jti, user_id=user.id, expires_at=expires_at)
        db.commit()

        return schemas.Token(
            access_token=access_token,
            refresh_token=refresh_token,
            token_type="bearer",
        )

    def refresh_access_token(self, db: Session, refresh_token: str) -> schemas.Token:
        """Rotate refresh token: revoke the used jti and issue a fresh token pair."""
        payload = verify_token_type(refresh_token, "refresh")
        if not payload:
            raise InvalidToken()

        username = payload.get("sub")
        jti = payload.get("jti")
        user = self.user_repo.get_by_username(db, username)
        if not user:
            raise InvalidToken("User not found")

        if jti:
            stored = self.token_repo.get_active(db, jti)
            if not stored or stored.user_id != user.id:
                raise InvalidToken()
            self.token_repo.revoke(db, stored)

        access_token = create_access_token(
            data={"sub": user.username},
            expires_delta=timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES),
        )
        new_refresh_token, new_jti, expires_at = create_refresh_token_with_meta(
            data={"sub": user.username}
        )
        self.token_repo.add(db, jti=new_jti, user_id=user.id, expires_at=expires_at)
        db.commit()

        return schemas.Token(
            access_token=access_token,
            refresh_token=new_refresh_token,
            token_type="bearer",
        )

    def get_current_user(self, db: Session, username: str):
        return self.user_repo.get_by_username(db, username)
