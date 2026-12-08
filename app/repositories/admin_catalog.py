from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models import Category, Inventory, InventoryMovement, Product, ProductVariant, Warehouse


class AdminCatalogRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get_product(self, product_id: int, *, for_update: bool = False) -> Product | None:
        statement = (
            select(Product)
            .where(Product.id == product_id)
            .options(
                selectinload(Product.categories),
                selectinload(Product.variants).selectinload(ProductVariant.inventories).selectinload(Inventory.warehouse),
            )
        )
        if for_update:
            statement = statement.with_for_update()
        return self.db.scalars(statement).unique().one_or_none()

    def get_product_by_slug(self, slug: str) -> Product | None:
        return self.db.scalars(select(Product).where(Product.slug == slug)).one_or_none()

    def list_products(self, *, offset: int = 0, limit: int = 50) -> list[Product]:
        statement = (
            select(Product)
            .options(
                selectinload(Product.categories),
                selectinload(Product.variants).selectinload(ProductVariant.inventories).selectinload(Inventory.warehouse),
            )
            .order_by(Product.id)
            .offset(offset)
            .limit(limit)
        )
        return list(self.db.scalars(statement).unique().all())

    def get_category(self, category_id: int) -> Category | None:
        return self.db.get(Category, category_id)

    def get_categories(self, category_ids: list[int]) -> list[Category]:
        if not category_ids:
            return []
        statement = select(Category).where(Category.id.in_(set(category_ids)))
        return list(self.db.scalars(statement).all())

    def list_categories(self) -> list[Category]:
        return list(self.db.scalars(select(Category).order_by(Category.name)).all())

    def get_variant(self, variant_id: int, *, for_update: bool = False) -> ProductVariant | None:
        statement = (
            select(ProductVariant)
            .where(ProductVariant.id == variant_id)
            .options(selectinload(ProductVariant.inventories).selectinload(Inventory.warehouse))
        )
        if for_update:
            statement = statement.with_for_update()
        return self.db.scalars(statement).unique().one_or_none()

    def get_warehouse_by_code(self, code: str, *, for_update: bool = False) -> Warehouse | None:
        statement = select(Warehouse).where(Warehouse.code == code)
        if for_update:
            statement = statement.with_for_update()
        return self.db.scalars(statement).one_or_none()

    def get_movement_by_reference(self, inventory_id: int, reference_code: str) -> InventoryMovement | None:
        statement = select(InventoryMovement).where(
            InventoryMovement.inventory_id == inventory_id,
            InventoryMovement.reference_code == reference_code,
        )
        return self.db.scalars(statement).one_or_none()

    def get_inventory(self, warehouse_id: int, variant_id: int, *, for_update: bool = False) -> Inventory | None:
        statement = select(Inventory).where(
            Inventory.warehouse_id == warehouse_id,
            Inventory.variant_id == variant_id,
        )
        if for_update:
            statement = statement.with_for_update()
        return self.db.scalars(statement).one_or_none()
