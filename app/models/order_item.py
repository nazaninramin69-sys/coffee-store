from sqlalchemy import BigInteger, CheckConstraint, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class OrderItem(Base):
    """Immutable commercial snapshot of the variant purchased at order time."""

    __tablename__ = "order_items"
    __table_args__ = (
        CheckConstraint("quantity > 0", name="ck_order_items_quantity_positive"),
        CheckConstraint("unit_price_toman >= 0", name="ck_order_items_unit_price_nonnegative"),
        CheckConstraint("unit_cost_toman IS NULL OR unit_cost_toman >= 0", name="ck_order_items_unit_cost_nonnegative"),
        CheckConstraint("total_price_toman >= 0", name="ck_order_items_total_price_nonnegative"),
        CheckConstraint("total_price_toman = unit_price_toman * quantity", name="ck_order_items_total_price_calculation"),
        CheckConstraint("length(trim(product_name)) > 0", name="ck_order_items_product_name_not_empty"),
        CheckConstraint("product_weight_grams > 0", name="ck_order_items_product_weight_positive"),
        CheckConstraint("length(trim(product_origin_country)) > 0", name="ck_order_items_origin_country_not_empty"),
        CheckConstraint("length(trim(product_processing)) > 0", name="ck_order_items_processing_not_empty"),
        CheckConstraint("length(trim(variant_sku)) > 0", name="ck_order_items_variant_sku_not_empty"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("orders.id", ondelete="RESTRICT"), nullable=False, index=True)
    variant_id: Mapped[int] = mapped_column(ForeignKey("product_variants.id", ondelete="RESTRICT"), nullable=False, index=True)
    product_name: Mapped[str] = mapped_column(String(150), nullable=False)
    product_weight_grams: Mapped[int] = mapped_column(Integer, nullable=False)
    product_origin_country: Mapped[str] = mapped_column(String(100), nullable=False)
    product_processing: Mapped[str] = mapped_column(String(100), nullable=False)
    variant_sku: Mapped[str] = mapped_column(String(64), nullable=False)
    variant_grind_type: Mapped[str] = mapped_column(String(30), nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    unit_price_toman: Mapped[int] = mapped_column(BigInteger, nullable=False)
    unit_cost_toman: Mapped[int | None] = mapped_column(BigInteger)
    total_price_toman: Mapped[int] = mapped_column(BigInteger, nullable=False)

    order: Mapped["Order"] = relationship(back_populates="items")
    variant: Mapped["ProductVariant"] = relationship(back_populates="order_items")
