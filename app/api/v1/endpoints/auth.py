from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.core.config import Settings, get_settings
from app.db.session import get_db
from app.models import User
from app.schemas.auth import (
    LoginRequest, LogoutRequest, MessageRead, RefreshRequest, RegisterRequest,
    TokenPair, UserRead,
)
from app.services.auth import AuthError, AuthService

router = APIRouter(prefix="/auth", tags=["Authentication"])


def _handle_auth_error(exc: AuthError) -> None:
    raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


@router.post("/register", response_model=UserRead, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, db: Session = Depends(get_db)):
    try:
        return AuthService(db).register(payload)
    except AuthError as exc:
        _handle_auth_error(exc)


@router.post("/login", response_model=TokenPair)
def login(
    payload: LoginRequest,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
):
    try:
        service = AuthService(db, settings)
        user = service.authenticate(payload)
        return service.issue_tokens(user)
    except AuthError as exc:
        _handle_auth_error(exc)
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail="Authentication is not configured") from exc


@router.post("/refresh", response_model=TokenPair)
def refresh(
    payload: RefreshRequest,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
):
    try:
        return AuthService(db, settings).refresh(payload.refresh_token)
    except AuthError as exc:
        _handle_auth_error(exc)
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail="Authentication is not configured") from exc


@router.post("/logout", response_model=MessageRead)
def logout(payload: LogoutRequest, db: Session = Depends(get_db)):
    AuthService(db).logout(payload.refresh_token)
    return {"message": "Logged out"}


@router.get("/me", response_model=UserRead)
def me(user: User = Depends(get_current_user)):
    return user
