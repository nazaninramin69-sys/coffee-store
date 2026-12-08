from sqlalchemy import Boolean, CheckConstraint, Index, Integer, String, Text, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.product_category import product_category


class Product(Base):
    """Coffee bean identity and origin information; sellable options live in ProductVariant."""

    __tablename__ = "products"
    __table_args__ = (
        CheckConstraint("altitude IS NULL OR altitude > 0", name="ck_products_altitude_positive"),
        CheckConstraint("length(trim(name)) > 0", name="ck_products_name_not_empty"),
        CheckConstraint("length(trim(slug)) > 0", name="ck_products_slug_not_empty"),
        CheckConstraint("length(trim(origin_country)) > 0", name="ck_products_origin_country_not_empty"),
        CheckConstraint("length(trim(processing)) > 0", name="ck_products_processing_not_empty"),
        Index("uq_products_slug_lower", text("lower(slug)"), unique=True),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    slug: Mapped[str] = mapped_column(String(180), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    origin_country: Mapped[str] = mapped_column(String(100), nullable=False)
    origin_region: Mapped[str | None] = mapped_column(String(150))
    variety: Mapped[str | None] = mapped_column(String(150))
    altitude: Mapped[int | None] = mapped_column(Integer)
    processing: Mapped[str] = mapped_column(String(100), nullable=False)
    tasting_notes: Mapped[str | None] = mapped_column(Text)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default=text("true"), nullable=False)

    categories: Mapped[list["Category"]] = relationship(
        secondary=product_category, back_populates="products", passive_deletes=True
    )
    variants: Mapped[list["ProductVariant"]] = relationship(
        back_populates="product", cascade="all, delete-orphan", order_by="ProductVariant.weight_grams"
    )
