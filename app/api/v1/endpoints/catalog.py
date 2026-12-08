from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.catalog import CategoryRead, ProductDetail, ProductListItem, ProductVariantRead
from app.services.catalog import CatalogService

router = APIRouter(tags=["Catalog"])


def _variant_read(variant) -> ProductVariantRead:
    available = sum(item.on_hand - item.reserved for item in variant.inventories)
    return ProductVariantRead(
        id=variant.id,
        sku=variant.sku,
        weight_grams=variant.weight_grams,
        grind_type=variant.grind_type,
        price_toman=variant.price_toman,
        is_active=variant.is_active,
        in_stock=available > 0,
    )


def _product_list_item(product) -> ProductListItem:
    return ProductListItem(
        id=product.id,
        name=product.name,
        slug=product.slug,
        origin_country=product.origin_country,
        origin_region=product.origin_region,
        processing=product.processing,
        variants=[_variant_read(v) for v in product.variants if v.is_active],
    )


@router.get("/products", response_model=list[ProductListItem])
def list_products(
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    products = CatalogService(db).list_products(offset=offset, limit=limit)
    return [_product_list_item(product) for product in products]


@router.get("/products/{slug}", response_model=ProductDetail)
def get_product(slug: str, db: Session = Depends(get_db)):
    product = CatalogService(db).get_product(slug)
    if product is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found")
    data = _product_list_item(product).model_dump()
    data.update(
        description=product.description,
        variety=product.variety,
        altitude=product.altitude,
        tasting_notes=product.tasting_notes,
        categories=[CategoryRead.model_validate(category).model_dump() for category in product.categories],
    )
    return data


@router.get("/categories", response_model=list[CategoryRead])
def list_categories(db: Session = Depends(get_db)):
    return CatalogService(db).list_categories()
