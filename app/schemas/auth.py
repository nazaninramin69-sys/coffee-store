from datetime import datetime
from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    field_validator,
    model_validator,
)

from app.security.phone import normalize_iranian_phone


class RegisterRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=150)
    email: EmailStr | None = None
    phone: str | None = None
    password: str = Field(min_length=12, max_length=128)

    @field_validator("full_name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        value = value.strip()
        if len(value) < 2:
            raise ValueError("Full name must contain at least 2 characters")
        return value

    @field_validator("email")
    @classmethod
    def clean_email(cls, value: EmailStr | None) -> EmailStr | None:
        return value.strip().lower() if value else None

    @field_validator("phone")
    @classmethod
    def clean_phone(cls, value: str | None) -> str | None:
        return normalize_iranian_phone(value) if value else None

    @model_validator(mode="after")
    def require_identity(self):
        if not self.email and not self.phone:
            raise ValueError("Provide an email address or an Iranian mobile number")
        return self


class LoginRequest(BaseModel):
    email: EmailStr | None = None
    phone: str | None = None
    password: str = Field(min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def clean_email(cls, value: EmailStr | None) -> EmailStr | None:
        return value.strip().lower() if value else None

    @field_validator("phone")
    @classmethod
    def clean_phone(cls, value: str | None) -> str | None:
        return normalize_iranian_phone(value) if value else None

    @model_validator(mode="after")
    def require_one_identity(self):
        if bool(self.email) == bool(self.phone):
            raise ValueError("Provide exactly one of email or phone")
        return self


class PhoneOTPRequest(BaseModel):
    phone: str
    purpose: Literal["verify_phone", "login"] = "verify_phone"

    @field_validator("phone")
    @classmethod
    def clean_phone(cls, value: str) -> str:
        return normalize_iranian_phone(value)


class PhoneOTPVerifyRequest(BaseModel):
    phone: str
    code: str = Field(pattern=r"^\d{6}$")
    purpose: Literal["verify_phone", "login"] = "verify_phone"

    @field_validator("phone")
    @classmethod
    def clean_phone(cls, value: str) -> str:
        return normalize_iranian_phone(value)


class PasswordResetRequest(BaseModel):
    phone: str

    @field_validator("phone")
    @classmethod
    def clean_phone(cls, value: str) -> str:
        return normalize_iranian_phone(value)


class PasswordResetConfirm(BaseModel):
    phone: str
    code: str = Field(pattern=r"^\d{6}$")
    new_password: str = Field(min_length=12, max_length=128)

    @field_validator("phone")
    @classmethod
    def clean_phone(cls, value: str) -> str:
        return normalize_iranian_phone(value)


class RefreshRequest(BaseModel):
    refresh_token: str = Field(min_length=40, max_length=200)


class LogoutRequest(BaseModel):
    refresh_token: str = Field(min_length=40, max_length=200)


class UserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    full_name: str
    email: str | None
    phone: str | None = None
    phone_verified_at: datetime | None = None
    is_active: bool
    is_admin: bool


class TokenPair(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int
    user: UserRead


class MessageRead(BaseModel):
    message: str
