from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.dependencies import require_admin_user
from app.db.session import get_db
from app.models import Category, Inventory, Product, ProductVariant
from app.schemas.admin_catalog import (
    CategoryAdminRead,
    CategoryCreate,
    CategoryUpdate,
    InventoryReceiptCreate,
    InventoryReceiptRead,
    ProductAdminRead,
    ProductCreate,
    ProductUpdate,
    VariantAdminRead,
    VariantCreate,
    VariantUpdate,
)
from app.services.admin_catalog import (
    AdminCatalogConflict,
    AdminCatalogNotFound,
    AdminCatalogService,
    AdminCatalogValidationError,
)

router = APIRouter(
    prefix="/admin",
    tags=["Admin Catalog"],
    dependencies=[Depends(require_admin_user)],
)


def _raise_http_error(exc: Exception) -> None:
    if isinstance(exc, AdminCatalogNotFound):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    if isinstance(exc, AdminCatalogConflict):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    if isinstance(exc, AdminCatalogValidationError):
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc
    raise exc


def _variant_admin_read(variant: ProductVariant) -> VariantAdminRead:
    on_hand = sum(item.on_hand for item in variant.inventories)
    reserved = sum(item.reserved for item in variant.inventories)
    return VariantAdminRead(
        id=variant.id,
        sku=variant.sku,
        weight_grams=variant.weight_grams,
        grind_type=variant.grind_type,
        price_toman=variant.price_toman,
        unit_cost_toman=variant.unit_cost_toman,
        is_active=variant.is_active,
        on_hand=on_hand,
        reserved=reserved,
        available=on_hand - reserved,
    )


def _product_admin_read(product: Product) -> ProductAdminRead:
    return ProductAdminRead(
        id=product.id,
        name=product.name,
        slug=product.slug,
        description=product.description,
        origin_country=product.origin_country,
        origin_region=product.origin_region,
        variety=product.variety,
        altitude=product.altitude,
        processing=product.processing,
        tasting_notes=product.tasting_notes,
        is_active=product.is_active,
        categories=[CategoryAdminRead.model_validate(item) for item in product.categories],
        variants=[_variant_admin_read(item) for item in product.variants],
    )


@router.get("/products", response_model=list[ProductAdminRead])
def admin_list_products(
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
):
    products = AdminCatalogService(db).repository.list_products(offset=offset, limit=limit)
    return [_product_admin_read(product) for product in products]


@router.post("/products", response_model=ProductAdminRead, status_code=status.HTTP_201_CREATED)
def admin_create_product(payload: ProductCreate, db: Session = Depends(get_db)):
    try:
        product = AdminCatalogService(db).create_product(payload)
        return _product_admin_read(product)
    except (AdminCatalogNotFound, AdminCatalogConflict, AdminCatalogValidationError) as exc:
        _raise_http_error(exc)


@router.patch("/products/{product_id}", response_model=ProductAdminRead)
def admin_update_product(product_id: int, payload: ProductUpdate, db: Session = Depends(get_db)):
    try:
        product = AdminCatalogService(db).update_product(product_id, payload)
        return _product_admin_read(product)
    except (AdminCatalogNotFound, AdminCatalogConflict, AdminCatalogValidationError) as exc:
        _raise_http_error(exc)


@router.post(
    "/products/{product_id}/variants",
    response_model=VariantAdminRead,
    status_code=status.HTTP_201_CREATED,
)
def admin_create_variant(product_id: int, payload: VariantCreate, db: Session = Depends(get_db)):
    try:
        variant = AdminCatalogService(db).create_variant(product_id, payload)
        return _variant_admin_read(variant)
    except (AdminCatalogNotFound, AdminCatalogConflict, AdminCatalogValidationError) as exc:
        _raise_http_error(exc)


@router.patch("/variants/{variant_id}", response_model=VariantAdminRead)
def admin_update_variant(variant_id: int, payload: VariantUpdate, db: Session = Depends(get_db)):
    try:
        variant = AdminCatalogService(db).update_variant(variant_id, payload)
        return _variant_admin_read(variant)
    except (AdminCatalogNotFound, AdminCatalogConflict, AdminCatalogValidationError) as exc:
        _raise_http_error(exc)


@router.post(
    "/variants/{variant_id}/stock-receipts",
    response_model=InventoryReceiptRead,
    status_code=status.HTTP_201_CREATED,
)
def admin_receive_stock(variant_id: int, payload: InventoryReceiptCreate, db: Session = Depends(get_db)):
    try:
        inventory, movement = AdminCatalogService(db).receive_stock(variant_id, payload)
        return InventoryReceiptRead(
            variant_id=variant_id,
            warehouse_code=inventory.warehouse.code,
            on_hand=inventory.on_hand,
            reserved=inventory.reserved,
            available=inventory.available,
            movement_id=movement.id,
            movement_type=movement.movement_type,
            quantity_delta=movement.quantity_delta,
        )
    except (AdminCatalogNotFound, AdminCatalogConflict, AdminCatalogValidationError) as exc:
        _raise_http_error(exc)


@router.post("/categories", response_model=CategoryAdminRead, status_code=status.HTTP_201_CREATED)
def admin_create_category(payload: CategoryCreate, db: Session = Depends(get_db)):
    try:
        category = AdminCatalogService(db).create_category(payload)
        return CategoryAdminRead.model_validate(category)
    except (AdminCatalogConflict, AdminCatalogValidationError) as exc:
        _raise_http_error(exc)


@router.patch("/categories/{category_id}", response_model=CategoryAdminRead)
def admin_update_category(category_id: int, payload: CategoryUpdate, db: Session = Depends(get_db)):
    try:
        category = AdminCatalogService(db).update_category(category_id, payload)
        return CategoryAdminRead.model_validate(category)
    except (AdminCatalogNotFound, AdminCatalogConflict, AdminCatalogValidationError) as exc:
        _raise_http_error(exc)
