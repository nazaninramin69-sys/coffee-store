from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.models import PhoneOTP, RefreshToken, User
from app.schemas.auth import LoginRequest, RegisterRequest
from app.security.otp import generate_otp, hash_otp, verify_otp_hash
from app.security.phone import normalize_iranian_phone
from app.security.tokens import (
    create_access_token,
    create_refresh_token,
    hash_password,
    hash_refresh_token,
    verify_password,
)
from app.services.sms import SmsDeliveryError, send_sms


class AuthError(Exception):
    def __init__(self, message: str, status_code: int = 400):
        self.message = message
        self.status_code = status_code
        super().__init__(message)


def _as_utc(value: datetime) -> datetime:
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value


class AuthService:
    def __init__(self, db: Session, settings: Settings | None = None):
        self.db = db
        self.settings = settings or get_settings()

    def register(self, payload: RegisterRequest) -> User:
        email = str(payload.email).strip().lower() if payload.email else None
        phone = normalize_iranian_phone(payload.phone) if payload.phone else None
        if phone and self.settings.is_production and self.settings.sms_provider == "disabled":
            raise AuthError("Phone registration is unavailable", 503)

        duplicate_conditions = []
        if email:
            duplicate_conditions.append(func.lower(User.email) == email)
        if phone:
            duplicate_conditions.append(User.phone == phone)

        if duplicate_conditions:
            from sqlalchemy import or_
            existing = self.db.scalar(select(User).where(or_(*duplicate_conditions)))
            if existing:
                raise AuthError("An account with this email or phone already exists", 409)

        user = User(
            full_name=payload.full_name,
            email=email,
            phone=phone,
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
            raise AuthError("An account with this email or phone already exists", 409) from exc
        return user

    def authenticate(self, payload: LoginRequest) -> User:
        if payload.email:
            identity = str(payload.email).strip().lower()
            user = self.db.scalar(select(User).where(func.lower(User.email) == identity).with_for_update().execution_options(populate_existing=True))
        else:
            phone = normalize_iranian_phone(payload.phone or "")
            user = self.db.scalar(select(User).where(User.phone == phone).with_for_update().execution_options(populate_existing=True))

        if not user or not verify_password(payload.password, user.hashed_password):
            raise AuthError("Invalid email or password", 401)
        if not user.is_active:
            raise AuthError("This account is inactive", 403)
        if payload.phone and (user.phone_verified_at is None or user.email is not None):
            raise AuthError("Phone login is unavailable until ownership is verified", 403)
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
        # Lock the user first, matching the password-reset and password-login path.
        # Re-read the token after obtaining the user lock to prevent stale rotation.
        user_id = self.db.scalar(select(RefreshToken.user_id).where(RefreshToken.token_hash == token_hash))
        if user_id is None:
            raise AuthError("Invalid refresh token", 401)
        user = self.db.get(User, user_id, with_for_update=True, populate_existing=True)
        if user is None:
            raise AuthError("Invalid refresh token", 401)
        stored = self.db.scalar(select(RefreshToken).where(RefreshToken.token_hash == token_hash)
                                .with_for_update().execution_options(populate_existing=True))
        now = datetime.now(timezone.utc)
        if not stored or stored.revoked_at is not None:
            raise AuthError("Invalid refresh token", 401)
        expires_at = _as_utc(stored.expires_at)
        if expires_at <= now or not user.is_active:
            stored.revoked_at = now
            self.db.commit()
            raise AuthError("Refresh token has expired", 401)
        stored.revoked_at = now
        self.db.flush()
        return self.issue_tokens(user)

    def logout(self, raw_token: str) -> None:
        stored = self.db.scalar(
            select(RefreshToken).where(RefreshToken.token_hash == hash_refresh_token(raw_token))
            .with_for_update().execution_options(populate_existing=True)
        )
        if stored and stored.revoked_at is None:
            stored.revoked_at = datetime.now(timezone.utc)
            self.db.commit()

    def request_phone_otp(self, phone: str, purpose: str) -> None:
        phone = normalize_iranian_phone(phone)
        now = datetime.now(timezone.utc)
        if purpose not in {"verify_phone", "login", "password_reset"}:
            raise AuthError("Unsupported OTP purpose", 422)
        if self.settings.is_production and self.settings.sms_provider == "disabled":
            raise AuthError("SMS delivery is not configured", 503)
        user = self.db.scalar(select(User).where(User.phone == phone).with_for_update().execution_options(populate_existing=True))

        # Legacy dual-identity accounts require manual ownership review before phone recovery.
        eligible = bool(user and user.is_active and user.email is None)
        if purpose == "verify_phone":
            eligible = bool(eligible and user.phone_verified_at is None)
        elif purpose == "login":
            eligible = bool(eligible and user.phone_verified_at is not None)

        # Do not disclose whether a phone number belongs to an account.
        if not eligible:
            return

        latest = self.db.scalar(
            select(PhoneOTP)
            .where(
                PhoneOTP.phone == phone,
                PhoneOTP.purpose == purpose,
                PhoneOTP.consumed_at.is_(None),
            )
            .order_by(PhoneOTP.created_at.desc())
            .with_for_update()
        )
        if latest and _as_utc(latest.created_at) > now - timedelta(
            seconds=self.settings.otp_resend_cooldown_seconds
        ):
            raise AuthError("Please wait before requesting another code", 429)

        self.db.execute(
            update(PhoneOTP)
            .where(
                PhoneOTP.phone == phone,
                PhoneOTP.purpose == purpose,
                PhoneOTP.consumed_at.is_(None),
            )
            .values(consumed_at=now)
        )

        code = generate_otp(self.settings.otp_length)
        otp = PhoneOTP(
            phone=phone,
            purpose=purpose,
            code_hash=hash_otp(phone, purpose, code, self.settings),
            expires_at=now + timedelta(seconds=self.settings.otp_ttl_seconds),
            created_at=now,
        )
        self.db.add(otp)
        try:
            self.db.commit()
        except IntegrityError as exc:
            self.db.rollback()
            raise AuthError("A verification code was just requested. Please wait before retrying.", 429) from exc

        try:
            send_sms(
                self.settings,
                phone,
                f"Your Coffee Store code is {code}. It expires in {self.settings.otp_ttl_seconds // 60} minutes.",
            )
        except SmsDeliveryError as exc:
            otp.consumed_at = datetime.now(timezone.utc)
            self.db.commit()
            raise AuthError("SMS delivery is not configured", 503) from exc

    def _consume_phone_otp(self, phone: str, code: str, purpose: str) -> PhoneOTP:
        phone = normalize_iranian_phone(phone)
        now = datetime.now(timezone.utc)
        otp = self.db.scalar(
            select(PhoneOTP)
            .where(
                PhoneOTP.phone == phone,
                PhoneOTP.purpose == purpose,
                PhoneOTP.consumed_at.is_(None),
            )
            .order_by(PhoneOTP.created_at.desc())
            .with_for_update()
        )
        if not otp:
            raise AuthError("Invalid or expired verification code", 401)

        if _as_utc(otp.expires_at) <= now:
            otp.consumed_at = now
            self.db.commit()
            raise AuthError("Invalid or expired verification code", 401)

        if otp.attempts >= self.settings.otp_max_attempts:
            otp.consumed_at = now
            self.db.commit()
            raise AuthError("Too many incorrect verification attempts", 429)

        if not verify_otp_hash(phone, purpose, code, otp.code_hash, self.settings):
            otp.attempts += 1
            if otp.attempts >= self.settings.otp_max_attempts:
                otp.consumed_at = now
            self.db.commit()
            raise AuthError("Invalid or expired verification code", 401)

        otp.consumed_at = now
        return otp

    def verify_phone_otp(self, phone: str, code: str, password: str | None) -> User:
        phone = normalize_iranian_phone(phone)
        user = self.db.scalar(select(User).where(User.phone == phone).with_for_update().execution_options(populate_existing=True))
        if (not user or not user.is_active or user.email is not None or user.phone_verified_at is not None
                or not password or not verify_password(password, user.hashed_password)):
            raise AuthError("Invalid registration credentials or verification code", 401)
        self._consume_phone_otp(phone, code, "verify_phone")
        user.phone_verified_at = datetime.now(timezone.utc)
        self.db.commit()
        self.db.refresh(user)
        return user

    def login_with_phone_otp(self, phone: str, code: str) -> dict:
        phone = normalize_iranian_phone(phone)
        user = self.db.scalar(select(User).where(User.phone == phone).with_for_update().execution_options(populate_existing=True))
        if not user or not user.is_active or user.email is not None or user.phone_verified_at is None:
            raise AuthError("Invalid or expired verification code", 401)
        self._consume_phone_otp(phone, code, "login")
        self.db.flush()
        return self.issue_tokens(user)

    def request_password_reset(self, phone: str) -> None:
        self.request_phone_otp(phone, "password_reset")

    def confirm_password_reset(self, phone: str, code: str, new_password: str) -> None:
        phone = normalize_iranian_phone(phone)
        user = self.db.scalar(select(User).where(User.phone == phone).with_for_update().execution_options(populate_existing=True))
        if not user or not user.is_active or user.email is not None:
            raise AuthError("Invalid or expired verification code", 401)
        self._consume_phone_otp(phone, code, "password_reset")
        user.hashed_password = hash_password(new_password)
        now = datetime.now(timezone.utc)
        # The holder of an unverified phone can recover an account safely by
        # choosing a new password instead of activating a stranger's password.
        if user.phone_verified_at is None:
            user.phone_verified_at = now
        self.db.flush()
        self.db.execute(update(PhoneOTP).where(PhoneOTP.phone == phone, PhoneOTP.consumed_at.is_(None))
                        .values(consumed_at=now))
        self.db.execute(
            update(RefreshToken)
            .where(RefreshToken.user_id == user.id, RefreshToken.revoked_at.is_(None))
            .values(revoked_at=now)
        )
        self.db.commit()
