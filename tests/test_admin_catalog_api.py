from app.models import InventoryMovement, Product, ProductVariant

ADMIN_HEADERS = {"X-Admin-API-Key": "test-admin-key"}


def product_payload(slug="ethiopia-yirgacheffe"):
    return {
        "name": "Ethiopia Yirgacheffe",
        "slug": slug,
        "description": "Floral and citrus notes",
        "origin_country": "Ethiopia",
        "origin_region": "Yirgacheffe",
        "processing": "Washed",
        "category_ids": [],
        "variants": [
            {
                "sku": "ETH-YIR-250-ESP",
                "weight_grams": 250,
                "grind_type": "espresso",
                "price_toman": 450000,
            }
        ],
    }


def test_admin_write_endpoints_require_key(client):
    response = client.post("/api/v1/admin/products", json=product_payload())
    assert response.status_code == 401


def test_create_product_variant_and_initial_zero_inventory(client, db_session):
    category = client.post(
        "/api/v1/admin/categories",
        headers=ADMIN_HEADERS,
        json={"name": "Single Origin", "slug": "single-origin"},
    )
    assert category.status_code == 201

    payload = product_payload()
    payload["category_ids"] = [category.json()["id"]]
    response = client.post("/api/v1/admin/products", headers=ADMIN_HEADERS, json=payload)

    assert response.status_code == 201, response.text
    body = response.json()
    assert body["slug"] == "ethiopia-yirgacheffe"
    assert body["categories"][0]["slug"] == "single-origin"
    assert body["variants"][0]["price_toman"] == 450000
    assert body["variants"][0]["on_hand"] == 0
    assert body["variants"][0]["available"] == 0
    assert db_session.query(Product).count() == 1
    assert db_session.query(ProductVariant).count() == 1


def test_duplicate_product_slug_returns_conflict(client):
    first = client.post("/api/v1/admin/products", headers=ADMIN_HEADERS, json=product_payload())
    assert first.status_code == 201
    second_payload = product_payload()
    second_payload["name"] = "Different Name"
    second = client.post("/api/v1/admin/products", headers=ADMIN_HEADERS, json=second_payload)
    assert second.status_code == 409


def test_update_product_and_deactivate_variant(client):
    created = client.post("/api/v1/admin/products", headers=ADMIN_HEADERS, json=product_payload())
    product = created.json()
    product_id = product["id"]
    variant_id = product["variants"][0]["id"]

    update = client.patch(
        f"/api/v1/admin/products/{product_id}",
        headers=ADMIN_HEADERS,
        json={"description": "Updated tasting description", "is_active": False},
    )
    assert update.status_code == 200
    assert update.json()["description"] == "Updated tasting description"
    assert update.json()["is_active"] is False

    variant_update = client.patch(
        f"/api/v1/admin/variants/{variant_id}",
        headers=ADMIN_HEADERS,
        json={"is_active": False},
    )
    assert variant_update.status_code == 200
    assert variant_update.json()["is_active"] is False


def test_stock_receipt_updates_inventory_and_writes_ledger(client, db_session):
    created = client.post("/api/v1/admin/products", headers=ADMIN_HEADERS, json=product_payload())
    variant_id = created.json()["variants"][0]["id"]

    response = client.post(
        f"/api/v1/admin/variants/{variant_id}/stock-receipts",
        headers=ADMIN_HEADERS,
        json={"quantity": 12, "warehouse_code": "MAIN", "reference_code": "PO-1001"},
    )

    assert response.status_code == 201, response.text
    body = response.json()
    assert body["on_hand"] == 12
    assert body["reserved"] == 0
    assert body["available"] == 12
    assert body["quantity_delta"] == 12
    assert db_session.query(InventoryMovement).count() == 1


def test_missing_category_id_returns_not_found(client):
    payload = product_payload()
    payload["category_ids"] = [999]
    response = client.post("/api/v1/admin/products", headers=ADMIN_HEADERS, json=payload)
    assert response.status_code == 404


def test_admin_api_is_disabled_when_key_is_not_configured(client):
    from app.core.config import Settings, get_settings
    from app.main import app

    app.dependency_overrides[get_settings] = lambda: Settings(admin_api_key=None)
    response = client.post("/api/v1/admin/products", json=product_payload())
    assert response.status_code == 503
    app.dependency_overrides[get_settings] = lambda: Settings(admin_api_key="test-admin-key")


def test_category_can_be_updated(client):
    created = client.post(
        "/api/v1/admin/categories",
        headers=ADMIN_HEADERS,
        json={"name": "Single Origin", "slug": "single-origin"},
    )
    category_id = created.json()["id"]
    updated = client.patch(
        f"/api/v1/admin/categories/{category_id}",
        headers=ADMIN_HEADERS,
        json={"description": "Traceable single-origin coffees"},
    )
    assert updated.status_code == 200
    assert updated.json()["description"] == "Traceable single-origin coffees"
