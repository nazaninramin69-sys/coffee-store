import pytest
from sqlalchemy.exc import IntegrityError

from app.models import Inventory, Product, ProductVariant, Warehouse


def make_product(db, slug="colombia-huila"):
    product = Product(
        name="Colombia Huila",
        slug=slug,
        origin_country="Colombia",
        processing="Natural",
    )
    db.add(product)
    db.commit()
    return product


def test_variant_requires_positive_price(db_session):
    product = make_product(db_session)
    db_session.add(
        ProductVariant(
            product_id=product.id,
            sku="COL-HUI-250-WB",
            weight_grams=250,
            grind_type="whole_bean",
            price_toman=0,
        )
    )

    with pytest.raises(IntegrityError):
        db_session.commit()

    db_session.rollback()


def test_inventory_cannot_reserve_more_than_on_hand(db_session):
    product = make_product(db_session)
    variant = ProductVariant(
        product_id=product.id,
        sku="COL-HUI-250-ESP",
        weight_grams=250,
        grind_type="espresso",
        price_toman=520000,
    )
    warehouse = Warehouse(code="MAIN", name="Main Warehouse")
    db_session.add_all([variant, warehouse])
    db_session.commit()

    db_session.add(
        Inventory(
            variant_id=variant.id,
            warehouse_id=warehouse.id,
            on_hand=2,
            reserved=3,
        )
    )

    with pytest.raises(IntegrityError):
        db_session.commit()

    db_session.rollback()


def test_variant_configuration_is_unique(db_session):
    product = make_product(db_session)
    values = {
        "product_id": product.id,
        "weight_grams": 250,
        "grind_type": "filter",
        "price_toman": 400000,
    }
    db_session.add(ProductVariant(sku="SKU-1", **values))
    db_session.commit()

    db_session.add(ProductVariant(sku="SKU-2", **values))
    with pytest.raises(IntegrityError):
        db_session.commit()

    db_session.rollback()


def test_product_slug_is_case_insensitive_unique(db_session):
    make_product(db_session, slug="ethiopia-yirgacheffe")

    db_session.add(
        Product(
            name="Ethiopia Yirgacheffe Duplicate",
            slug="ETHIOPIA-YIRGACHEFFE",
            origin_country="Ethiopia",
            processing="Washed",
        )
    )

    with pytest.raises(IntegrityError):
        db_session.commit()

    db_session.rollback()
