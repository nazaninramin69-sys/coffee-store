from sqlalchemy.orm import configure_mappers

import app.models as _models  # noqa: F401
from app.db.base import Base


def test_all_models_are_imported_and_mappers_configure():
    configure_mappers()

    expected_tables = {
        "product_category",
        "products",
        "categories",
        "product_variants",
        "warehouses",
        "inventories",
        "inventory_movements",
        "inventory_reservations",
        "users",
        "addresses",
        "orders",
        "order_items",
        "coupons",
        "payments",
        "refresh_tokens",
        "phone_otps",
        "auth_rate_limit_buckets",
        "carts",
        "cart_items",
        "refunds",
        "shipping_methods",
    }

    assert set(Base.metadata.tables) == expected_tables
