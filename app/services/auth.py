from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.models import RefreshToken, User
from app.schemas.auth import LoginRequest, RegisterRequest
from app.security.tokens import (
    create_access_token,
    create_refresh_token,
    hash_password,
    hash_refresh_token,
    verify_password,
)


class AuthError(Exception):
    def __init__(self, message: str, status_code: int = 400):
        self.message = message
        self.status_code = status_code
        super().__init__(message)


class AuthService:
    def __init__(self, db: Session, settings: Settings | None = None):
        self.db = db
        self.settings = settings or get_settings()

    def register(self, payload: RegisterRequest) -> User:
        email = str(payload.email).strip().lower()
        existing = self.db.scalar(select(User).where(func.lower(User.email) == email))
        if existing:
            raise AuthError("An account with this email already exists", 409)
        user = User(
            full_name=payload.full_name,
            email=email,
            hashed_password=hash_password(payload.password),
            is_active=True,
            is_admin=False,
        )
        self.db.add(user)
        try:
            self.db.commit()
            self.db.refresh(user)
        except IntegrityError as exc:
            self.db.rollback()
            raise AuthError("An account with this email already exists", 409) from exc
        return user

    def authenticate(self, payload: LoginRequest) -> User:
        email = str(payload.email).strip().lower()
        user = self.db.scalar(select(User).where(func.lower(User.email) == email))
        if not user or not verify_password(payload.password, user.hashed_password):
            raise AuthError("Invalid email or password", 401)
        if not user.is_active:
            raise AuthError("This account is inactive", 403)
        return user

    def issue_tokens(self, user: User) -> dict:
        access_token = create_access_token(user.id, self.settings)
        raw_refresh = create_refresh_token()
        now = datetime.now(timezone.utc)
        expires_at = now + timedelta(days=self.settings.refresh_token_days)
        self.db.add(
            RefreshToken(
                user_id=user.id,
                token_hash=hash_refresh_token(raw_refresh),
                expires_at=expires_at,
            )
        )
        self.db.commit()
        return {
            "access_token": access_token,
            "refresh_token": raw_refresh,
            "token_type": "bearer",
            "expires_in": self.settings.access_token_minutes * 60,
            "user": user,
        }

    def refresh(self, raw_token: str) -> dict:
        token_hash = hash_refresh_token(raw_token)
        statement = (
            select(RefreshToken)
            .where(RefreshToken.token_hash == token_hash)
            .with_for_update()
        )
        stored = self.db.scalar(statement)
        now = datetime.now(timezone.utc)
        if not stored or stored.revoked_at is not None:
            raise AuthError("Invalid refresh token", 401)
        expires_at = stored.expires_at
        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=timezone.utc)
        if expires_at <= now or not stored.user.is_active:
            stored.revoked_at = now
            self.db.commit()
            raise AuthError("Refresh token has expired", 401)
        user = stored.user
        stored.revoked_at = now
        self.db.flush()
        return self.issue_tokens(user)

    def logout(self, raw_token: str) -> None:
        stored = self.db.scalar(
            select(RefreshToken).where(RefreshToken.token_hash == hash_refresh_token(raw_token))
        )
        if stored and stored.revoked_at is None:
            stored.revoked_at = datetime.now(timezone.utc)
            self.db.commit()
