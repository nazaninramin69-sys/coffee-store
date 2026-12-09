from datetime import datetime

from sqlalchemy import BigInteger, Boolean, CheckConstraint, DateTime, ForeignKey, Index, Integer, String, UniqueConstraint, func, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class ProductVariant(Base):
    """A purchasable product configuration: pack weight + grind type + SKU + price."""

    __tablename__ = "product_variants"
    __table_args__ = (
        CheckConstraint("weight_grams > 0", name="ck_product_variants_weight_positive"),
        CheckConstraint("price_toman > 0", name="ck_product_variants_price_positive"),
        CheckConstraint("unit_cost_toman IS NULL OR unit_cost_toman >= 0", name="ck_product_variants_unit_cost_nonnegative"),
        CheckConstraint(
            "grind_type IN ('whole_bean', 'espresso', 'moka_pot', 'filter', 'french_press', 'cold_brew', 'turkish', 'other')",
            name="ck_product_variants_grind_type_valid",
        ),
        CheckConstraint("length(trim(sku)) > 0", name="ck_product_variants_sku_not_empty"),
        UniqueConstraint("product_id", "weight_grams", "grind_type", name="uq_product_variant_configuration"),
        Index("uq_product_variants_sku_lower", text("lower(sku)"), unique=True),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id", ondelete="RESTRICT"), nullable=False, index=True)
    sku: Mapped[str] = mapped_column(String(64), nullable=False)
    weight_grams: Mapped[int] = mapped_column(Integer, nullable=False)
    grind_type: Mapped[str] = mapped_column(String(30), nullable=False)
    price_toman: Mapped[int] = mapped_column(BigInteger, nullable=False)
    unit_cost_toman: Mapped[int | None] = mapped_column(BigInteger)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default=text("true"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)

    product: Mapped["Product"] = relationship(back_populates="variants")
    inventories: Mapped[list["Inventory"]] = relationship(back_populates="variant", cascade="all, delete-orphan")
    order_items: Mapped[list["OrderItem"]] = relationship(back_populates="variant", passive_deletes="all")
