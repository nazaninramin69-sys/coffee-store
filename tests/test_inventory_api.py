from app.models import Inventory, InventoryMovement, InventoryReservation

from app.security.tokens import create_access_token

ADMIN_HEADERS = {"Authorization": "Bearer " + create_access_token(1, settings=__import__("app.core.config", fromlist=["Settings"]).Settings(jwt_secret_key="test-secret-key-for-coffee-store-auth-123456"))}


def create_variant(client, slug="ethiopia-yirgacheffe"):
    response = client.post(
        "/api/v1/admin/products",
        headers=ADMIN_HEADERS,
        json={
            "name": "Ethiopia Yirgacheffe",
            "slug": slug,
            "origin_country": "Ethiopia",
            "origin_region": "Yirgacheffe",
            "processing": "Washed",
            "category_ids": [],
            "variants": [{
                "sku": f"{slug.upper()}-250-ESP",
                "weight_grams": 250,
                "grind_type": "espresso",
                "price_toman": 450000,
            }],
        },
    )
    assert response.status_code == 201, response.text
    return response.json()["variants"][0]["id"]


def receive(client, variant_id, quantity=20, reference="RECEIPT-001"):
    response = client.post(
        f"/api/v1/admin/variants/{variant_id}/stock-receipts",
        headers=ADMIN_HEADERS,
        json={
            "quantity": quantity,
            "warehouse_code": "MAIN",
            "reference_code": reference,
            "note": "Test stock receipt",
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


def test_reservation_reduces_available_not_on_hand(client, db_session):
    variant_id = create_variant(client)
    receive(client, variant_id, 20)

    response = client.post(
        f"/api/v1/admin/variants/{variant_id}/reservations",
        headers=ADMIN_HEADERS,
        json={
            "quantity": 5,
            "warehouse_code": "MAIN",
            "reference_code": "ORDER-1001-LINE-1",
            "note": "Checkout reservation",
        },
    )

    assert response.status_code == 201, response.text
    body = response.json()
    assert body["on_hand"] == 20
    assert body["reserved"] == 5
    assert body["available"] == 15
    assert body["status"] == "active"
    assert db_session.query(InventoryReservation).count() == 1
    # Reservation is not a physical stock movement.
    assert db_session.query(InventoryMovement).count() == 1


def test_cannot_reserve_more_than_available(client):
    variant_id = create_variant(client)
    receive(client, variant_id, 3)

    response = client.post(
        f"/api/v1/admin/variants/{variant_id}/reservations",
        headers=ADMIN_HEADERS,
        json={
            "quantity": 4,
            "warehouse_code": "MAIN",
            "reference_code": "ORDER-OVER-ALLOCATED",
        },
    )
    assert response.status_code == 409


def test_reservation_reference_is_unique(client):
    variant_id = create_variant(client)
    receive(client, variant_id, 10)
    payload = {
        "quantity": 2,
        "warehouse_code": "MAIN",
        "reference_code": "ORDER-UNIQUE-1",
    }
    first = client.post(
        f"/api/v1/admin/variants/{variant_id}/reservations",
        headers=ADMIN_HEADERS,
        json=payload,
    )
    second = client.post(
        f"/api/v1/admin/variants/{variant_id}/reservations",
        headers=ADMIN_HEADERS,
        json=payload,
    )
    assert first.status_code == 201
    assert second.status_code == 409


def test_release_reservation_restores_available_stock(client, db_session):
    variant_id = create_variant(client)
    receive(client, variant_id, 12)
    reserved = client.post(
        f"/api/v1/admin/variants/{variant_id}/reservations",
        headers=ADMIN_HEADERS,
        json={
            "quantity": 4,
            "warehouse_code": "MAIN",
            "reference_code": "ORDER-RELEASE-1",
        },
    ).json()

    response = client.post(
        f"/api/v1/admin/reservations/{reserved['reservation_id']}/release",
        headers=ADMIN_HEADERS,
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["status"] == "released"
    assert body["on_hand"] == 12
    assert body["reserved"] == 0
    assert body["available"] == 12

    again = client.post(
        f"/api/v1/admin/reservations/{reserved['reservation_id']}/release",
        headers=ADMIN_HEADERS,
    )
    assert again.status_code == 409
    assert db_session.query(InventoryMovement).count() == 1


def test_fulfill_reservation_decreases_physical_and_reserved_stock(client, db_session):
    variant_id = create_variant(client)
    receive(client, variant_id, 15)
    reserved = client.post(
        f"/api/v1/admin/variants/{variant_id}/reservations",
        headers=ADMIN_HEADERS,
        json={
            "quantity": 4,
            "warehouse_code": "MAIN",
            "reference_code": "ORDER-FULFILL-1",
        },
    ).json()

    response = client.post(
        f"/api/v1/admin/reservations/{reserved['reservation_id']}/fulfill",
        headers=ADMIN_HEADERS,
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["status"] == "fulfilled"
    assert body["on_hand"] == 11
    assert body["reserved"] == 0
    assert body["available"] == 11
    assert body["movement_type"] == "sale"
    assert body["quantity_delta"] == -4
    sale = db_session.query(InventoryMovement).filter_by(movement_type="sale").one()
    assert sale.quantity_delta == -4

    again = client.post(
        f"/api/v1/admin/reservations/{reserved['reservation_id']}/fulfill",
        headers=ADMIN_HEADERS,
    )
    assert again.status_code == 409


def test_adjustment_cannot_reduce_on_hand_below_reserved(client):
    variant_id = create_variant(client)
    receive(client, variant_id, 10)
    client.post(
        f"/api/v1/admin/variants/{variant_id}/reservations",
        headers=ADMIN_HEADERS,
        json={
            "quantity": 6,
            "warehouse_code": "MAIN",
            "reference_code": "ORDER-ADJ-1",
        },
    )

    response = client.post(
        f"/api/v1/admin/variants/{variant_id}/stock-adjustments",
        headers=ADMIN_HEADERS,
        json={
            "quantity_delta": -5,
            "warehouse_code": "MAIN",
            "reference_code": "ADJ-BELOW-RESERVED",
        },
    )
    assert response.status_code == 409


def test_adjustment_and_return_write_physical_movement_rows(client, db_session):
    variant_id = create_variant(client)
    receive(client, variant_id, 10)

    adjustment = client.post(
        f"/api/v1/admin/variants/{variant_id}/stock-adjustments",
        headers=ADMIN_HEADERS,
        json={
            "quantity_delta": -2,
            "warehouse_code": "MAIN",
            "reference_code": "ADJ-DAMAGE-1",
            "note": "Two damaged packs",
        },
    )
    assert adjustment.status_code == 201, adjustment.text
    assert adjustment.json()["on_hand"] == 8
    assert adjustment.json()["quantity_delta"] == -2

    returned = client.post(
        f"/api/v1/admin/variants/{variant_id}/stock-returns",
        headers=ADMIN_HEADERS,
        json={
            "quantity": 1,
            "warehouse_code": "MAIN",
            "reference_code": "RETURN-1001",
            "note": "Customer return",
        },
    )
    assert returned.status_code == 201, returned.text
    assert returned.json()["on_hand"] == 9
    assert returned.json()["movement_type"] == "return"
    assert db_session.query(InventoryMovement).count() == 3


def test_movement_reference_is_idempotency_guard(client):
    variant_id = create_variant(client)
    payload = {
        "quantity": 5,
        "warehouse_code": "MAIN",
        "reference_code": "RECEIPT-DUPLICATE",
    }
    first = client.post(
        f"/api/v1/admin/variants/{variant_id}/stock-receipts",
        headers=ADMIN_HEADERS,
        json=payload,
    )
    second = client.post(
        f"/api/v1/admin/variants/{variant_id}/stock-receipts",
        headers=ADMIN_HEADERS,
        json=payload,
    )
    assert first.status_code == 201
    assert second.status_code == 409


def test_inventory_balance_and_movement_history_endpoints(client):
    variant_id = create_variant(client)
    receive(client, variant_id, 9)

    balance = client.get(
        f"/api/v1/admin/variants/{variant_id}/inventory",
        headers=ADMIN_HEADERS,
    )
    assert balance.status_code == 200
    assert balance.json()[0]["available"] == 9

    movements = client.get(
        f"/api/v1/admin/variants/{variant_id}/movements?offset=0&limit=10",
        headers=ADMIN_HEADERS,
    )
    assert movements.status_code == 200
    assert movements.json()["total"] == 1
    assert movements.json()["items"][0]["movement_type"] == "receipt"


def test_inventory_admin_endpoints_require_admin_key(client):
    response = client.get("/api/v1/admin/variants/1/inventory")
    assert response.status_code == 401
