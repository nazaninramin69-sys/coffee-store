from datetime import datetime

from sqlalchemy import BigInteger, CheckConstraint, DateTime, ForeignKey, Index, String, UniqueConstraint, func, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class Payment(Base):
    __tablename__ = "payments"
    __table_args__ = (
        CheckConstraint("amount_toman > 0", name="ck_payments_amount_positive"),
        CheckConstraint("status IN ('pending', 'successful', 'failed', 'refunded')", name="ck_payments_status_valid"),
        CheckConstraint("length(trim(payment_method)) > 0", name="ck_payments_method_not_empty"),
        CheckConstraint("transaction_id IS NULL OR length(trim(transaction_id)) > 0", name="ck_payments_transaction_id_not_empty"),
        UniqueConstraint("authority", name="uq_payments_authority"),
        Index("uq_payments_open_order", "order_id", unique=True,
              postgresql_where=text("status IN ('pending', 'successful')"),
              sqlite_where=text("status IN ('pending', 'successful')")),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("orders.id", ondelete="RESTRICT"), nullable=False, index=True)
    amount_toman: Mapped[int] = mapped_column(BigInteger, nullable=False)
    payment_method: Mapped[str] = mapped_column(String(50), nullable=False)
    status: Mapped[str] = mapped_column(String(30), default="pending", nullable=False)
    transaction_id: Mapped[str | None] = mapped_column(String(255), unique=True)
    authority: Mapped[str | None] = mapped_column(String(100))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)
    order: Mapped["Order"] = relationship(back_populates="payments")
