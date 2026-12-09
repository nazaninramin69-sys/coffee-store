from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.core.config import Settings, get_settings
from app.db.session import get_db
from app.models import User
from app.schemas.auth import (
    LoginRequest,
    LogoutRequest,
    MessageRead,
    PasswordResetConfirm,
    PasswordResetRequest,
    PhoneOTPRequest,
    PhoneOTPVerifyRequest,
    RefreshRequest,
    RegisterRequest,
    TokenPair,
    UserRead,
)
from app.services.auth import AuthError, AuthService
from app.services.rate_limit import (
    RateLimitExceeded,
    RateLimitRule,
    enforce_rate_limits,
)

router = APIRouter(prefix="/auth", tags=["Authentication"])


def _handle_auth_error(exc: AuthError) -> None:
    headers = {"Retry-After": str(exc.status_code == 429 and 60 or 0)} if exc.status_code == 429 else None
    raise HTTPException(
        status_code=exc.status_code,
        detail=exc.message,
        headers=headers,
    ) from exc


def _ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"


def _limit(
    db: Session,
    settings: Settings,
    request: Request,
    action: str,
    *,
    identity: str | None = None,
    ip_limit: int | None = None,
    identity_limit: int | None = None,
    window_seconds: int | None = None,
    ip_window_seconds: int | None = None,
) -> None:
    if not settings.auth_rate_limit_enabled:
        return
    window = window_seconds or settings.auth_rate_limit_window_seconds
    rules = []
    if ip_limit is not None:
        rules.append(
            RateLimitRule(
                subject=f"ip:{_ip(request)}",
                max_attempts=ip_limit,
                window_seconds=ip_window_seconds or window,
            )
        )
    if identity and identity_limit is not None:
        rules.append(
            RateLimitRule(
                subject=f"identity:{identity}",
                max_attempts=identity_limit,
                window_seconds=window,
            )
        )
    try:
        enforce_rate_limits(db, action, rules, settings)
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail="Authentication is not configured") from exc
    except RateLimitExceeded as exc:
        raise HTTPException(
            status_code=429,
            detail="Too many requests. Please try again later.",
            headers={"Retry-After": str(exc.retry_after)},
        ) from exc


@router.post("/register", response_model=UserRead, status_code=status.HTTP_201_CREATED)
def register(
    payload: RegisterRequest,
    request: Request,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
):
    identity = payload.email or payload.phone
    _limit(
        db, settings, request, "register",
        identity=identity, ip_limit=5, identity_limit=5,
        window_seconds=3600,
    )
    try:
        return AuthService(db, settings).register(payload)
    except AuthError as exc:
        _handle_auth_error(exc)


@router.post("/login", response_model=TokenPair)
def login(
    payload: LoginRequest,
    request: Request,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
):
    _limit(
        db, settings, request, "login",
        identity=payload.email or payload.phone,
        ip_limit=20, identity_limit=10,
        window_seconds=900,
    )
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
    request: Request,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
):
    _limit(db, settings, request, "refresh", ip_limit=30, window_seconds=900)
    try:
        return AuthService(db, settings).refresh(payload.refresh_token)
    except AuthError as exc:
        _handle_auth_error(exc)
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail="Authentication is not configured") from exc


@router.post("/logout", response_model=MessageRead)
def logout(
    payload: LogoutRequest,
    request: Request,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
):
    _limit(db, settings, request, "logout", ip_limit=30, window_seconds=900)
    AuthService(db, settings).logout(payload.refresh_token)
    return {"message": "Logged out"}


@router.post("/phone/otp/request", response_model=MessageRead)
def request_phone_otp(
    payload: PhoneOTPRequest,
    request: Request,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
):
    _limit(
        db, settings, request, "phone_otp_request",
        identity=payload.phone, ip_limit=10, identity_limit=3,
        window_seconds=900, ip_window_seconds=3600,
    )
    try:
        AuthService(db, settings).request_phone_otp(payload.phone, payload.purpose)
    except AuthError as exc:
        _handle_auth_error(exc)
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail="Authentication is not configured") from exc
    return {"message": "If the phone number is eligible, a verification code has been sent."}


@router.post("/phone/otp/verify")
def verify_phone_otp(
    payload: PhoneOTPVerifyRequest,
    request: Request,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
):
    _limit(
        db, settings, request, "phone_otp_verify",
        identity=payload.phone, ip_limit=20, identity_limit=5,
        window_seconds=600,
    )
    try:
        service = AuthService(db, settings)
        if payload.purpose == "login":
            return TokenPair.model_validate(
                service.login_with_phone_otp(payload.phone, payload.code)
            )
        service.verify_phone_otp(payload.phone, payload.code, payload.password)
        return {"message": "Phone number verified"}
    except AuthError as exc:
        _handle_auth_error(exc)
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail="Authentication is not configured") from exc


@router.post("/password-reset/request", response_model=MessageRead)
def request_password_reset(
    payload: PasswordResetRequest,
    request: Request,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
):
    _limit(
        db, settings, request, "password_reset_request",
        identity=payload.phone, ip_limit=10, identity_limit=3,
        window_seconds=900, ip_window_seconds=3600,
    )
    try:
        AuthService(db, settings).request_password_reset(payload.phone)
    except AuthError as exc:
        _handle_auth_error(exc)
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail="Authentication is not configured") from exc
    return {"message": "If the phone number is registered, a reset code has been sent."}


@router.post("/password-reset/confirm", response_model=MessageRead)
def confirm_password_reset(
    payload: PasswordResetConfirm,
    request: Request,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
):
    _limit(
        db, settings, request, "password_reset_confirm",
        identity=payload.phone, ip_limit=20, identity_limit=5,
        window_seconds=600,
    )
    try:
        AuthService(db, settings).confirm_password_reset(
            payload.phone, payload.code, payload.new_password
        )
    except AuthError as exc:
        _handle_auth_error(exc)
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail="Authentication is not configured") from exc
    return {"message": "Password has been reset. Please sign in again."}


@router.get("/me", response_model=UserRead)
def me(user: User = Depends(get_current_user)):
    return user
