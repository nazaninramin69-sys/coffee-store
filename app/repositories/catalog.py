from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models import Category, Product, ProductVariant


class CatalogRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def list_active_products(self, *, offset: int = 0, limit: int = 20) -> list[Product]:
        statement = (
            select(Product)
            .where(Product.is_active.is_(True))
            .options(
                selectinload(Product.categories),
                selectinload(Product.variants).selectinload(ProductVariant.inventories),
            )
            .order_by(Product.id)
            .offset(offset)
            .limit(limit)
        )
        return list(self.db.scalars(statement).unique().all())

    def get_active_product_by_slug(self, slug: str) -> Product | None:
        statement = (
            select(Product)
            .where(Product.slug == slug, Product.is_active.is_(True))
            .options(
                selectinload(Product.categories),
                selectinload(Product.variants).selectinload(ProductVariant.inventories),
            )
        )
        return self.db.scalars(statement).unique().one_or_none()

    def list_categories(self) -> list[Category]:
        statement = select(Category).order_by(Category.name)
        return list(self.db.scalars(statement).all())
