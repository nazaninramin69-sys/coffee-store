from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import Category, Inventory, InventoryMovement, Product, ProductVariant, Warehouse
from app.repositories.admin_catalog import AdminCatalogRepository
from app.schemas.admin_catalog import (
    CategoryCreate,
    CategoryUpdate,
    InventoryReceiptCreate,
    ProductCreate,
    ProductUpdate,
    VariantCreate,
    VariantUpdate,
)


class AdminCatalogError(Exception):
    pass


class AdminCatalogNotFound(AdminCatalogError):
    pass


class AdminCatalogConflict(AdminCatalogError):
    pass


class AdminCatalogValidationError(AdminCatalogError):
    pass


class AdminCatalogService:
    """Write use cases. Each public method owns its transaction boundary."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.repository = AdminCatalogRepository(db)

    def _commit(self) -> None:
        try:
            self.db.commit()
        except IntegrityError as exc:
            self.db.rollback()
            raise AdminCatalogConflict("A unique or database constraint was violated") from exc

    def _get_or_create_main_warehouse(self) -> Warehouse:
        warehouse = self.repository.get_warehouse_by_code("MAIN")
        if warehouse is None:
            warehouse = Warehouse(code="MAIN", name="Main Warehouse")
            self.db.add(warehouse)
            self.db.flush()
        return warehouse

    def _validate_categories(self, category_ids: list[int]) -> list[Category]:
        if len(category_ids) != len(set(category_ids)):
            raise AdminCatalogValidationError("category_ids must not contain duplicates")
        categories = self.repository.get_categories(category_ids)
        if len(categories) != len(set(category_ids)):
            raise AdminCatalogNotFound("One or more categories do not exist")
        return categories

    def create_product(self, payload: ProductCreate) -> Product:
        categories = self._validate_categories(payload.category_ids)
        warehouse = self._get_or_create_main_warehouse()
        product = Product(
            name=payload.name,
            slug=payload.slug,
            description=payload.description,
            origin_country=payload.origin_country,
            origin_region=payload.origin_region,
            variety=payload.variety,
            altitude=payload.altitude,
            processing=payload.processing,
            tasting_notes=payload.tasting_notes,
            categories=categories,
        )
        for variant_payload in payload.variants:
            variant = ProductVariant(**variant_payload.model_dump())
            variant.inventories.append(Inventory(warehouse=warehouse, on_hand=0, reserved=0))
            product.variants.append(variant)
        self.db.add(product)
        self._commit()
        return self.repository.get_product(product.id)  # type: ignore[return-value]

    def update_product(self, product_id: int, payload: ProductUpdate) -> Product:
        product = self.repository.get_product(product_id, for_update=True)
        if product is None:
            raise AdminCatalogNotFound("Product not found")
        changes = payload.model_dump(exclude_unset=True)
        category_ids = changes.pop("category_ids", None)
        non_nullable = {"name", "slug", "origin_country", "processing", "is_active"}
        if any(key in non_nullable and value is None for key, value in changes.items()):
            raise AdminCatalogValidationError("Non-nullable product fields cannot be set to null")
        if category_ids is not None:
            product.categories = self._validate_categories(category_ids)
        for key, value in changes.items():
            setattr(product, key, value)
        self._commit()
        return self.repository.get_product(product.id)  # type: ignore[return-value]

    def create_variant(self, product_id: int, payload: VariantCreate) -> ProductVariant:
        product = self.repository.get_product(product_id, for_update=True)
        if product is None:
            raise AdminCatalogNotFound("Product not found")
        if not product.is_active:
            raise AdminCatalogValidationError("Cannot add a variant to an inactive product")
        warehouse = self._get_or_create_main_warehouse()
        variant = ProductVariant(product_id=product.id, **payload.model_dump())
        variant.inventories.append(Inventory(warehouse=warehouse, on_hand=0, reserved=0))
        self.db.add(variant)
        self._commit()
        return self.repository.get_variant(variant.id)  # type: ignore[return-value]

    def update_variant(self, variant_id: int, payload: VariantUpdate) -> ProductVariant:
        variant = self.repository.get_variant(variant_id, for_update=True)
        if variant is None:
            raise AdminCatalogNotFound("Variant not found")
        changes = payload.model_dump(exclude_unset=True)
        if any(value is None and key != "unit_cost_toman" for key, value in changes.items()):
            raise AdminCatalogValidationError("Variant fields cannot be set to null")
        for key, value in changes.items():
            setattr(variant, key, value)
        self._commit()
        return self.repository.get_variant(variant.id)  # type: ignore[return-value]

    def create_category(self, payload: CategoryCreate) -> Category:
        category = Category(**payload.model_dump())
        self.db.add(category)
        self._commit()
        return self.repository.get_category(category.id)  # type: ignore[return-value]

    def update_category(self, category_id: int, payload: CategoryUpdate) -> Category:
        category = self.repository.get_category(category_id)
        if category is None:
            raise AdminCatalogNotFound("Category not found")
        changes = payload.model_dump(exclude_unset=True)
        if any(key in {"name", "slug"} and value is None for key, value in changes.items()):
            raise AdminCatalogValidationError("Category name and slug cannot be null")
        for key, value in changes.items():
            setattr(category, key, value)
        self._commit()
        return self.repository.get_category(category.id)  # type: ignore[return-value]

    def receive_stock(self, variant_id: int, payload: InventoryReceiptCreate) -> tuple[Inventory, InventoryMovement]:
        variant = self.repository.get_variant(variant_id, for_update=True)
        if variant is None:
            raise AdminCatalogNotFound("Variant not found")
        if not variant.is_active:
            raise AdminCatalogValidationError("Cannot receive stock for an inactive variant")
        warehouse = self.repository.get_warehouse_by_code(payload.warehouse_code, for_update=True)
        if warehouse is None:
            raise AdminCatalogNotFound("Warehouse not found")
        inventory = self.repository.get_inventory(warehouse.id, variant.id, for_update=True)
        if inventory is None:
            inventory = Inventory(warehouse_id=warehouse.id, variant_id=variant.id, on_hand=0, reserved=0)
            self.db.add(inventory)
            self.db.flush()
        if payload.reference_code and self.repository.get_movement_by_reference(
            inventory.id, payload.reference_code
        ):
            raise AdminCatalogConflict("This inventory reference_code has already been used")
        inventory.on_hand += payload.quantity
        movement = InventoryMovement(
            inventory=inventory,
            movement_type="receipt",
            quantity_delta=payload.quantity,
            reference_code=payload.reference_code,
            note=payload.note,
        )
        self.db.add(movement)
        self._commit()
        return inventory, movement
