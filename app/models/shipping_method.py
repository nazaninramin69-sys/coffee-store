from sqlalchemy import BigInteger, Boolean, CheckConstraint, Integer, String, text
from sqlalchemy.orm import Mapped, mapped_column
from app.db.base import Base


class ShippingMethod(Base):
    __tablename__ = "shipping_methods"
    __table_args__ = (
        CheckConstraint("base_toman >= 0 AND per_kg_toman >= 0", name="ck_shipping_rates_nonnegative"),
        CheckConstraint("free_threshold_toman IS NULL OR free_threshold_toman >= 0", name="ck_shipping_free_threshold"),
        CheckConstraint("max_weight_grams IS NULL OR max_weight_grams > 0", name="ck_shipping_max_weight"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(40), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    base_toman: Mapped[int] = mapped_column(BigInteger, nullable=False)
    per_kg_toman: Mapped[int] = mapped_column(BigInteger, nullable=False)
    free_threshold_toman: Mapped[int | None] = mapped_column(BigInteger)
    max_weight_grams: Mapped[int | None] = mapped_column(Integer)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default=text("true"), nullable=False)
