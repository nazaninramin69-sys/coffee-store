from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import select

from app.core.config import Settings, get_settings
from app.main import app
from app.models import Coupon, InventoryMovement, InventoryReservation, Order, Payment, User
from app.security.tokens import create_access_token
from tests.test_cart_checkout_api import setup_customer, SECRET


@pytest.fixture
def mock_settings():
    previous = app.dependency_overrides[get_settings]
    settings = Settings(jwt_secret_key=SECRET, app_env="test", payment_provider="mock",
                        payment_mock_secret="test-mock-payment-secret-at-least-32-chars")
    app.dependency_overrides[get_settings] = lambda: settings
    try:
        yield settings
    finally:
        app.dependency_overrides[get_settings] = previous


def checkout(client, db, coupon=None):
    user, address, _, variant, inventory, headers = setup_customer(db)
    assert client.post("/api/v1/cart/items", headers=headers, json={"variant_id": variant.id, "quantity": 2}).status_code == 200
    if coupon:
        db.add(coupon)
        db.commit()
    response = client.post("/api/v1/checkout", headers=headers,
                           json={"address_id": address.id, "coupon_code": coupon.code if coupon else None})
    assert response.status_code == 201, response.text
    return response.json()["order"], inventory, headers


def start(client, order, headers):
    response = client.post(f"/api/v1/orders/{order['id']}/payment", headers=headers)
    assert response.status_code == 200, response.text
    return response.json()["payment"]


def proof(client, payment, headers, outcome="success"):
    response = client.post(f"/api/v1/payments/mock/{payment['authority']}/simulate", headers=headers, json={"outcome": outcome})
    assert response.status_code == 200, response.text
    return response.json()


def callback(client, payload):
    return client.post("/api/v1/payments/mock/callback", json=payload)


def admin_headers():
    return {"Authorization": "Bearer " + create_access_token(1, Settings(jwt_secret_key=SECRET))}


def test_payment_success_is_atomic_and_replay_safe(client, db_session, mock_settings):
    order, inv, headers = checkout(client, db_session)
    payment = start(client, order, headers)
    assert payment["amount_toman"] == order["total_toman"]
    assert start(client, order, headers)["id"] == payment["id"]
    payload = proof(client, payment, headers)
    assert callback(client, {**payload, "proof": "0" * 64}).status_code == 400
    result = callback(client, payload)
    assert result.status_code == 200, result.text
    assert result.json()["order_status"] == "paid"
    assert callback(client, payload).status_code == 200
    assert start(client, order, headers)["id"] == payment["id"]
    db_session.refresh(inv)
    assert (inv.on_hand, inv.reserved) == (8, 0)
    assert db_session.query(InventoryMovement).count() == 1
    assert db_session.query(InventoryReservation).one().status == "fulfilled"
    assert db_session.query(Payment).one().status == "successful"
    assert client.post(f"/api/v1/orders/{order['id']}/cancel", headers=headers).status_code == 409


def test_failure_can_retry_but_old_proof_cannot_charge(client, db_session, mock_settings):
    order, inv, headers = checkout(client, db_session)
    first = start(client, order, headers)
    success = proof(client, first, headers)
    failure = proof(client, first, headers, "failure")
    assert callback(client, failure).json()["payment"]["status"] == "failed"
    assert callback(client, failure).status_code == 200
    assert callback(client, success).status_code == 409
    db_session.refresh(inv)
    assert (inv.on_hand, inv.reserved) == (10, 2)
    second = start(client, order, headers)
    assert first["id"] != second["id"]
    assert callback(client, proof(client, second, headers)).status_code == 200


def test_cancel_closes_mock_and_restores_coupon(client, db_session, mock_settings):
    coupon = Coupon(code="PAYTEST", discount_type="fixed", discount_value=1000,
                    minimum_order_amount_toman=0, usage_limit=2, used_count=0, is_active=True)
    order, inv, headers = checkout(client, db_session, coupon)
    payment = start(client, order, headers)
    payload = proof(client, payment, headers)
    assert client.post(f"/api/v1/orders/{order['id']}/cancel", headers=headers).status_code == 200
    assert callback(client, payload).status_code == 409
    db_session.refresh(inv)
    db_session.refresh(coupon)
    assert (inv.on_hand, inv.reserved, coupon.used_count) == (10, 0, 0)
    assert db_session.query(Payment).one().status == "failed"


def test_expiry_releases_stock_and_blocks_late_callback(client, db_session, mock_settings):
    order, inv, headers = checkout(client, db_session)
    payment = start(client, order, headers)
    payload = proof(client, payment, headers)
    row = db_session.get(Order, order["id"])
    row.payment_due_at = datetime.now(timezone.utc) - timedelta(seconds=1)
    db_session.commit()
    assert callback(client, payload).status_code == 409
    assert client.post("/api/v1/admin/orders/expire", headers=headers).status_code == 403
    response = client.post("/api/v1/admin/orders/expire", headers=admin_headers())
    assert response.json()["cancelled_order_ids"] == [order["id"]]
    assert client.post("/api/v1/admin/orders/expire", headers=admin_headers()).json()["cancelled_order_ids"] == []
    db_session.refresh(inv)
    assert (inv.on_hand, inv.reserved) == (10, 0)


def test_admin_transitions_and_customer_denied(client, db_session, mock_settings):
    order, _, headers = checkout(client, db_session)
    url = f"/api/v1/admin/orders/{order['id']}/status"
    assert client.get("/api/v1/admin/orders", headers=headers).status_code == 403
    assert client.patch(url, headers=admin_headers(), json={"status": "processing"}).status_code == 409
    assert callback(client, proof(client, start(client, order, headers), headers)).status_code == 200
    assert client.patch(url, headers=admin_headers(), json={"status": "shipped"}).status_code == 409
    for state in ["processing", "shipped", "delivered"]:
        assert client.patch(url, headers=headers, json={"status": state}).status_code == 403
        response = client.patch(url, headers=admin_headers(), json={"status": state})
        assert response.status_code == 200, response.text
        assert response.json()["status"] == state
    assert client.get("/api/v1/admin/orders?status=delivered", headers=admin_headers()).json()[0]["id"] == order["id"]


def test_mock_disabled_in_production(client, db_session, mock_settings):
    order, _, headers = checkout(client, db_session)
    mock_settings.app_env = "production"
    assert client.post(f"/api/v1/orders/{order['id']}/payment", headers=headers).status_code == 503
    assert db_session.query(Payment).count() == 0


def test_payment_ownership(client, db_session, mock_settings):
    order, _, headers = checkout(client, db_session)
    assert client.post(f"/api/v1/orders/{order['id']}/payment", headers=admin_headers()).status_code == 404
    payment = start(client, order, headers)
    assert client.post(f"/api/v1/payments/mock/{payment['authority']}/simulate", headers=admin_headers(), json={"outcome": "success"}).status_code == 404


def test_inconsistent_reservations_fail_closed(client, db_session, mock_settings):
    order, inv, headers = checkout(client, db_session)
    payment = start(client, order, headers)
    payload = proof(client, payment, headers)
    row = db_session.query(InventoryReservation).one()
    row.quantity = 1
    db_session.commit()
    assert callback(client, payload).status_code == 409
    db_session.refresh(inv)
    assert (inv.on_hand, inv.reserved) == (10, 2)
    assert db_session.query(InventoryMovement).count() == 0
    assert db_session.query(Payment).one().status == "pending"


def test_order_reservations_cannot_be_manually_released_or_fulfilled(client, db_session, mock_settings):
    order, inv, headers = checkout(client, db_session)
    reservation = db_session.query(InventoryReservation).one()
    for action in ("release", "fulfill"):
        assert client.post(f"/api/v1/admin/reservations/{reservation.id}/{action}", headers=admin_headers()).status_code == 409
    assert callback(client, proof(client, start(client, order, headers), headers)).status_code == 200


def test_zero_total_order_needs_no_gateway(client, db_session):
    user, address, _, variant, inventory, headers = setup_customer(db_session)
    variant.price_toman = 5_000_000
    coupon = Coupon(code="FREEALL", discount_type="percentage", discount_value=10000,
                    minimum_order_amount_toman=0, used_count=0, is_active=True)
    db_session.add(coupon)
    db_session.commit()
    assert client.post("/api/v1/cart/items", headers=headers, json={"variant_id": variant.id, "quantity": 1}).status_code == 200
    response = client.post("/api/v1/checkout", headers=headers, json={"address_id": address.id, "coupon_code": coupon.code})
    assert response.status_code == 201, response.text
    order = response.json()["order"]
    assert order["total_toman"] == 0
    assert start(client, order, headers) is None
    assert start(client, order, headers) is None
    db_session.refresh(inventory)
    assert (inventory.on_hand, inventory.reserved) == (9, 0)
    assert db_session.query(Payment).count() == 0
