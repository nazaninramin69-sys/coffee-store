from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, Index, Integer, String, func, text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class PhoneOTP(Base):
    __tablename__ = "phone_otps"
    __table_args__ = (
        CheckConstraint(
            "purpose IN ('verify_phone', 'login', 'password_reset')",
            name="ck_phone_otps_purpose_valid",
        ),
        CheckConstraint("attempts >= 0", name="ck_phone_otps_attempts_nonnegative"),
        Index("ix_phone_otps_phone_purpose_created", "phone", "purpose", "created_at"),
        Index("ix_phone_otps_expires_at", "expires_at"),
        Index(
            "uq_phone_otps_one_pending",
            "phone",
            "purpose",
            unique=True,
            postgresql_where=text("consumed_at IS NULL"),
            sqlite_where=text("consumed_at IS NULL"),
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    phone: Mapped[str] = mapped_column(String(20), nullable=False)
    purpose: Mapped[str] = mapped_column(String(30), nullable=False)
    code_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    consumed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    attempts: Mapped[int] = mapped_column(Integer, default=0, server_default=text("0"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
