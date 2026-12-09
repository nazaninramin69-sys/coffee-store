from datetime import datetime

from sqlalchemy import BigInteger, Boolean, CheckConstraint, DateTime, Index, Integer, String, func, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class Coupon(Base):
    """For percentage coupons discount_value is basis points (1500 = 15%); fixed coupons use Toman."""

    __tablename__ = "coupons"
    __table_args__ = (
        CheckConstraint("length(trim(code)) > 0", name="ck_coupons_code_not_empty"),
        CheckConstraint("discount_type IN ('percentage', 'fixed')", name="ck_coupons_discount_type_valid"),
        CheckConstraint("discount_value > 0", name="ck_coupons_discount_value_positive"),
        CheckConstraint("discount_type != 'percentage' OR discount_value <= 10000", name="ck_coupons_percentage_max_100"),
        CheckConstraint("minimum_order_amount_toman >= 0", name="ck_coupons_minimum_order_nonnegative"),
        CheckConstraint("used_count >= 0", name="ck_coupons_used_count_nonnegative"),
        CheckConstraint("usage_limit IS NULL OR usage_limit > 0", name="ck_coupons_usage_limit_positive"),
        CheckConstraint("expires_at IS NULL OR starts_at IS NULL OR expires_at > starts_at", name="ck_coupons_expiration_after_start"),
        CheckConstraint("per_user_limit IS NULL OR per_user_limit > 0", name="ck_coupons_per_user_limit_positive"),
        CheckConstraint("maximum_discount_toman IS NULL OR maximum_discount_toman > 0", name="ck_coupons_max_discount_positive"),
        Index("uq_coupons_code_lower", text("lower(code)"), unique=True),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(50), nullable=False)
    discount_type: Mapped[str] = mapped_column(String(20), nullable=False)
    discount_value: Mapped[int] = mapped_column(BigInteger, nullable=False)
    minimum_order_amount_toman: Mapped[int] = mapped_column(BigInteger, default=0, server_default="0", nullable=False)
    usage_limit: Mapped[int | None] = mapped_column(Integer)
    per_user_limit: Mapped[int | None] = mapped_column(Integer)
    maximum_discount_toman: Mapped[int | None] = mapped_column(BigInteger)
    used_count: Mapped[int] = mapped_column(Integer, default=0, server_default="0", nullable=False)
    starts_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default=text("true"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    orders: Mapped[list["Order"]] = relationship(back_populates="coupon", passive_deletes=True)
