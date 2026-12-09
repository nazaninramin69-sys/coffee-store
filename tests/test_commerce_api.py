from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import sessionmaker

from app.models import Coupon, InventoryMovement, InventoryReservation, Order, Payment, Refund, User, Address
from app.services.order_maintenance import expire_sweep
from app.services.payment import PaymentService
from app.services.cart import CartService
from tests.test_cart_checkout_api import setup_customer
from tests.test_payment_api import mock_settings, admin_headers, checkout, start, proof, callback

BASE = "/api/v1"


def coupon_payload(**kwargs):
    return {"code": "LIMITED", "discount_type": "percentage", "discount_value": 2000,
            "maximum_discount_toman": 60000, "per_user_limit": 1, "usage_limit": 3, **kwargs}


def shipping_payload(**kwargs):
    return {"code": "EXPRESS", "name": "Express", "base_toman": 90000,
            "per_kg_toman": 30000, "max_weight_grams": 1000, **kwargs}


def add(client, headers, variant, quantity=2):
    assert client.post(BASE+"/cart/items", headers=headers, json={"variant_id": variant.id, "quantity": quantity}).status_code == 200


def test_coupon_admin_validation_and_permissions(client, db_session):
    url = BASE + "/admin/coupons"
    _, _, _, _, _, headers = setup_customer(db_session)
    assert client.get(url, headers=headers).status_code == 403
    assert client.post(url, headers=headers, json=coupon_payload()).status_code == 403
    assert client.post(url, headers=admin_headers(), json=coupon_payload(discount_value=10001)).status_code == 422
    assert client.post(url, headers=admin_headers(), json=coupon_payload(starts_at="2027-01-01T10:00:00")).status_code == 422
    r = client.post(url, headers=admin_headers(), json=coupon_payload())
    assert r.status_code == 201, r.text
    cid = r.json()["id"]
    assert client.post(url, headers=admin_headers(), json=coupon_payload(code="limited")).status_code == 409
    assert client.put(f"{url}/{cid}", headers=admin_headers(), json=coupon_payload(code="OTHER")).status_code == 409
    r = client.put(f"{url}/{cid}", headers=admin_headers(), json=coupon_payload(is_active=False))
    assert r.status_code == 200 and not r.json()["is_active"]
    assert client.get(url, headers=admin_headers()).json()[0]["id"] == cid


def test_coupon_cap_per_user_limit_and_cancel_release(client, db_session):
    _, address, _, variant, inv, headers = setup_customer(db_session)
    r = client.post(BASE+"/admin/coupons", headers=admin_headers(), json=coupon_payload())
    assert r.status_code == 201, r.text
    payload = {"address_id": address.id, "coupon_code": "limited"}
    add(client, headers, variant)
    quote = client.post(BASE+"/checkout/quote", headers=headers, json=payload)
    assert quote.status_code == 200, quote.text
    assert quote.json()["discount_amount_toman"] == 60000
    assert db_session.query(Order).count() == 0
    db_session.refresh(inv)
    assert inv.reserved == 0 and db_session.query(Coupon).one().used_count == 0
    first = client.post(BASE+"/checkout", headers=headers, json=payload)
    assert first.status_code == 201, first.text
    order = first.json()["order"]
    assert order["coupon_code_snapshot"] == "LIMITED"
    assert order["total_toman"] == quote.json()["total_toman"]
    add(client, headers, variant)
    denied = client.post(BASE+"/checkout", headers=headers, json=payload)
    assert denied.status_code == 422 and "per-customer" in denied.json()["detail"]
    assert client.post(BASE+f"/orders/{order['id']}/cancel", headers=headers).status_code == 200
    assert client.post(BASE+"/checkout", headers=headers, json=payload).status_code == 201


def test_shipping_quote_snapshot_and_admin_update(client, db_session):
    _, address, _, variant, _, headers = setup_customer(db_session)
    url = BASE+"/admin/shipping/methods"
    assert client.get(BASE+"/shipping/methods", headers=headers).json()[0]["code"] == "STANDARD"
    assert client.post(url, headers=headers, json=shipping_payload()).status_code == 403
    r = client.post(url, headers=admin_headers(), json=shipping_payload())
    assert r.status_code == 201, r.text
    mid = r.json()["id"]
    assert client.post(url, headers=admin_headers(), json=shipping_payload(code="express")).status_code == 409
    add(client, headers, variant, 5)
    payload = {"address_id": address.id, "shipping_method_code": "express"}
    assert client.post(BASE+"/checkout/quote", headers=headers, json=payload).status_code == 422
    assert client.post(BASE+"/checkout", headers=headers, json=payload).status_code == 422
    assert client.put(url+f"/{mid}", headers=admin_headers(), json=shipping_payload(max_weight_grams=2000)).status_code == 200
    q = client.post(BASE+"/checkout/quote", headers=headers, json=payload)
    assert q.status_code == 200, q.text
    assert q.json()["total_weight_grams"] == 1250 and q.json()["shipping_cost_toman"] == 150000
    order = client.post(BASE+"/checkout", headers=headers, json=payload).json()["order"]
    assert order["shipping_method_code"] == "EXPRESS" and order["total_toman"] == q.json()["total_toman"]
    assert client.put(url+f"/{mid}", headers=admin_headers(), json=shipping_payload(name="Changed", is_active=False)).status_code == 200
    assert "EXPRESS" not in [r["code"] for r in client.get(BASE+"/shipping/methods", headers=headers).json()]
    saved = client.get(BASE+f"/orders/{order['id']}", headers=headers).json()
    assert saved["shipping_method_name"] == "Express" and saved["shipping_cost_toman"] == 150000
    add(client, headers, variant)
    assert client.post(BASE+"/checkout", headers=headers, json=payload).status_code == 422


def test_standard_can_be_overridden_and_free_threshold(client, db_session):
    _, address, _, variant, _, headers = setup_customer(db_session)
    r = client.post(BASE+"/admin/shipping/methods", headers=admin_headers(), json=shipping_payload(
        code="STANDARD", name="Post", max_weight_grams=None, free_threshold_toman=500000))
    assert r.status_code == 201, r.text
    add(client, headers, variant, 1)
    r = client.post(BASE+"/checkout/quote", headers=headers, json={"address_id": address.id})
    assert r.status_code == 200 and r.json()["shipping_cost_toman"] == 0 and r.json()["shipping_method_name"] == "Post"
    assert len(client.get(BASE+"/shipping/methods", headers=headers).json()) == 1


def test_quote_ownership_and_domestic_only(client, db_session):
    _, address, _, variant, _, headers = setup_customer(db_session)
    add(client, headers, variant)
    assert client.post(BASE+"/checkout/quote", headers=headers, json={"address_id": 9999}).status_code == 404
    address.country = "France"
    db_session.commit()
    for path in ("/checkout", "/checkout/quote"):
        assert client.post(BASE+path, headers=headers, json={"address_id": address.id}).status_code == 422


def paid(client, db, coupon=None):
    order, inv, headers = checkout(client, db, coupon)
    p = start(client, order, headers)
    assert callback(client, proof(client, p, headers)).status_code == 200
    return order, inv, headers, p


def test_full_refund_idempotent_stock_audit_and_privacy(client, db_session, mock_settings):
    coupon = Coupon(code="REFUND", discount_type="fixed", discount_value=1000, used_count=0, is_active=True)
    order, inv, headers, payment = paid(client, db_session, coupon)
    url = BASE+f"/admin/orders/{order['id']}/refund"
    payload = {"reason": "Customer cancellation before shipment"}
    assert client.post(url, headers=headers, json=payload).status_code == 403
    r = client.post(url, headers=admin_headers(), json=payload)
    assert r.status_code == 200, r.text
    refund = r.json()
    assert refund["amount_toman"] == order["total_toman"] and refund["provider_reference"].startswith("mock-refund:")
    assert client.post(url, headers=admin_headers(), json=payload).json()["id"] == refund["id"]
    db_session.refresh(inv)
    db_session.refresh(coupon)
    assert (inv.on_hand, inv.reserved, coupon.used_count) == (10, 0, 1)
    assert db_session.query(Refund).count() == 1
    assert db_session.get(Payment, payment["id"]).status == "refunded"
    assert db_session.get(Order, order["id"]).status == "refunded"
    assert db_session.query(InventoryReservation).one().status == "fulfilled"
    assert sorted(m.quantity_delta for m in db_session.query(InventoryMovement)) == [-2, 2]
    customer_url = BASE+f"/orders/{order['id']}/refund"
    customer = client.get(customer_url, headers=headers).json()
    assert customer["amount_toman"] == refund["amount_toman"] and "admin_id" not in customer and "reason" not in customer
    assert client.get(customer_url, headers=admin_headers()).status_code == 404
    assert client.get(url, headers=admin_headers()).json()["id"] == refund["id"]


def test_refund_rejects_pending_and_shipped(client, db_session, mock_settings):
    order, inv, headers = checkout(client, db_session)
    url = BASE+f"/admin/orders/{order['id']}/refund"
    payload = {"reason": "Not shipped?"}
    assert client.post(url, headers=admin_headers(), json=payload).status_code == 409
    assert callback(client, proof(client, start(client, order, headers), headers)).status_code == 200
    for status in ("processing", "shipped"):
        assert client.patch(BASE+f"/admin/orders/{order['id']}/status", headers=admin_headers(), json={"status": status}).status_code == 200
    assert client.post(url, headers=admin_headers(), json=payload).status_code == 409
    db_session.refresh(inv)
    assert inv.on_hand == 8 and db_session.query(Refund).count() == 0


def test_refund_mock_production_and_corrupt_audit_fail_closed(client, db_session, mock_settings):
    order, inv, _, _ = paid(client, db_session)
    url = BASE+f"/admin/orders/{order['id']}/refund"
    payload = {"reason": "Request refund"}
    mock_settings.app_env = "production"
    assert client.post(url, headers=admin_headers(), json=payload).status_code == 503
    mock_settings.app_env = "test"
    sale = db_session.query(InventoryMovement).one()
    sale.quantity_delta = -1
    db_session.commit()
    assert client.post(url, headers=admin_headers(), json=payload).status_code == 409
    db_session.refresh(inv)
    assert inv.on_hand == 8 and db_session.query(Refund).count() == 0


def test_expiry_sweep_does_not_starve_after_unreconciled_order(client, db_session, db_engine):
    user, address, _, variant, inv, headers = setup_customer(db_session)
    ids = []
    for _ in range(2):
        add(client, headers, variant, 1)
        order = client.post(BASE+"/checkout", headers=headers, json={"address_id": address.id}).json()["order"]
        row = db_session.get(Order, order["id"])
        row.payment_due_at = datetime.now(timezone.utc)-timedelta(seconds=1)
        ids.append(row.id)
        db_session.commit()
    # First order cannot auto-close an unknown provider payment.
    db_session.add(Payment(order_id=ids[0], amount_toman=570000, payment_method="external", status="pending"))
    db_session.commit()
    result = expire_sweep(sessionmaker(bind=db_engine, autoflush=False), batch_size=1)
    assert result == {"cancelled": 1, "skipped": 1}
    db_session.expire_all()
    assert db_session.get(Order, ids[0]).status == "pending"
    assert db_session.get(Order, ids[1]).status == "cancelled"
    assert db_session.get(type(inv), inv.id).reserved == 1


def test_refund_blocks_old_callback_and_payment_restart(client, db_session, mock_settings):
    order, inv, headers = checkout(client, db_session)
    p = start(client, order, headers)
    payload = proof(client, p, headers)
    assert callback(client, payload).status_code == 200
    r = client.post(BASE+f"/admin/orders/{order['id']}/refund", headers=admin_headers(), json={"reason": "Customer cancellation"})
    assert r.status_code == 200, r.text
    assert callback(client, payload).status_code == 409
    assert client.post(BASE+f"/orders/{order['id']}/payment", headers=headers).status_code == 409
    db_session.refresh(inv)
    assert (inv.on_hand, inv.reserved) == (10, 0)


def test_refund_zero_total_requires_separate_policy(client, db_session, mock_settings):
    _, address, _, variant, inv, headers = setup_customer(db_session)
    variant.price_toman = 5000000
    db_session.add(Coupon(code="FREE", discount_type="percentage", discount_value=10000, is_active=True))
    db_session.commit()
    add(client, headers, variant, 1)
    order = client.post(BASE+"/checkout", headers=headers, json={"address_id": address.id, "coupon_code": "FREE"}).json()["order"]
    assert order["total_toman"] == 0
    assert start(client, order, headers) is None
    response = client.post(BASE+f"/admin/orders/{order['id']}/refund", headers=admin_headers(), json={"reason": "Free order"})
    assert response.status_code == 409
    db_session.refresh(inv)
    assert inv.on_hand == 9 and db_session.query(Refund).count() == 0
