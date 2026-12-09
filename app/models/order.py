from datetime import datetime

from sqlalchemy import BigInteger, CheckConstraint, DateTime, ForeignKey, String, func, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class Order(Base):
    __tablename__ = "orders"
    __table_args__ = (
        CheckConstraint("status IN ('pending', 'paid', 'processing', 'shipped', 'delivered', 'cancelled', 'refunded')", name="ck_orders_status_valid"),
        CheckConstraint("length(trim(order_number)) > 0", name="ck_orders_order_number_not_empty"),
        CheckConstraint("length(trim(shipping_recipient)) > 0", name="ck_orders_shipping_recipient_not_empty"),
        CheckConstraint("length(trim(shipping_phone)) > 0", name="ck_orders_shipping_phone_not_empty"),
        CheckConstraint("length(trim(shipping_country)) > 0", name="ck_orders_shipping_country_not_empty"),
        CheckConstraint("length(trim(shipping_city)) > 0", name="ck_orders_shipping_city_not_empty"),
        CheckConstraint("length(trim(shipping_address)) > 0", name="ck_orders_shipping_address_not_empty"),
        CheckConstraint("length(trim(shipping_postal_code)) > 0", name="ck_orders_shipping_postal_code_not_empty"),
        CheckConstraint("subtotal_toman >= 0", name="ck_orders_subtotal_nonnegative"),
        CheckConstraint("discount_amount_toman >= 0", name="ck_orders_discount_nonnegative"),
        CheckConstraint("discount_amount_toman <= subtotal_toman", name="ck_orders_discount_not_exceed_subtotal"),
        CheckConstraint("shipping_cost_toman >= 0", name="ck_orders_shipping_cost_nonnegative"),
        CheckConstraint("total_toman >= 0", name="ck_orders_total_nonnegative"),
        CheckConstraint("total_toman = subtotal_toman - discount_amount_toman + shipping_cost_toman", name="ck_orders_total_calculation"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    order_number: Mapped[str] = mapped_column(String(30), unique=True, index=True, nullable=False)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    shipping_recipient: Mapped[str] = mapped_column(String(150), nullable=False)
    shipping_phone: Mapped[str] = mapped_column(String(20), nullable=False)
    shipping_country: Mapped[str] = mapped_column(String(100), nullable=False)
    shipping_city: Mapped[str] = mapped_column(String(100), nullable=False)
    shipping_province: Mapped[str | None] = mapped_column(String(100))
    shipping_address: Mapped[str] = mapped_column(String(500), nullable=False)
    shipping_postal_code: Mapped[str] = mapped_column(String(20), nullable=False)
    coupon_id: Mapped[int | None] = mapped_column(ForeignKey("coupons.id", ondelete="SET NULL"), index=True)
    coupon_code_snapshot: Mapped[str | None] = mapped_column(String(50))
    shipping_method_code: Mapped[str | None] = mapped_column(String(40))
    shipping_method_name: Mapped[str | None] = mapped_column(String(100))
    status: Mapped[str] = mapped_column(String(30), default="pending", server_default=text("'pending'"), nullable=False)
    subtotal_toman: Mapped[int] = mapped_column(BigInteger, nullable=False)
    discount_amount_toman: Mapped[int] = mapped_column(BigInteger, default=0, server_default="0", nullable=False)
    shipping_cost_toman: Mapped[int] = mapped_column(BigInteger, default=0, server_default="0", nullable=False)
    total_toman: Mapped[int] = mapped_column(BigInteger, nullable=False)
    payment_due_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False, index=True)

    user: Mapped["User"] = relationship(back_populates="orders")
    items: Mapped[list["OrderItem"]] = relationship(back_populates="order", passive_deletes="all")
    coupon: Mapped["Coupon | None"] = relationship(back_populates="orders")
    payments: Mapped[list["Payment"]] = relationship(back_populates="order", passive_deletes="all")
