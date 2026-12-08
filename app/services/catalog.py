from app.models import Product
from app.repositories.catalog import CatalogRepository
from sqlalchemy.orm import Session


class CatalogService:
    """Application-level read use cases for the public catalog."""

    def __init__(self, db: Session) -> None:
        self.repository = CatalogRepository(db)

    def list_products(self, *, offset: int = 0, limit: int = 20) -> list[Product]:
        return self.repository.list_active_products(offset=offset, limit=limit)

    def get_product(self, slug: str) -> Product | None:
        return self.repository.get_active_product_by_slug(slug)

    def list_categories(self):
        return self.repository.list_categories()
