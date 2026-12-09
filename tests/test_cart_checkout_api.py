from app.core.config import Settings
from app.models import Address, Coupon, Inventory, Product, ProductVariant, User, Warehouse
from app.security.tokens import create_access_token, hash_password


SECRET = "test-secret-key-for-coffee-store-auth-123456"


def setup_customer(db_session):
    user = User(
        full_name="Cart Customer",
        email="cart-customer@example.com",
        hashed_password=hash_password("correct-horse-battery-123"),
        is_active=True,
        is_admin=False,
    )
    db_session.add(user)
    db_session.flush()
    address = Address(
        user_id=user.id,
        title="Home",
        recipient_name="Cart Customer",
        phone="09123456789",
        country="Iran",
        city="Tehran",
        province="Tehran",
        address_line="Example street, No. 10",
        postal_code="1234567890",
        is_default=True,
    )
    db_session.add(address)
    product = Product(
        name="Ethiopia Yirgacheffe",
        slug="ethiopia-yirgacheffe-cart",
        origin_country="Ethiopia",
        processing="Washed",
    )
    db_session.add(product)
    db_session.flush()
    variant = ProductVariant(
        product_id=product.id,
        sku="ETH-YIR-250-CART",
        weight_grams=250,
        grind_type="espresso",
        price_toman=500000,
    )
    warehouse = Warehouse(code="MAIN", name="Main Warehouse")
    db_session.add_all([variant, warehouse])
    db_session.flush()
    inventory = Inventory(
        variant_id=variant.id,
        warehouse_id=warehouse.id,
        on_hand=10,
        reserved=0,
    )
    db_session.add(inventory)
    db_session.commit()
    token = create_access_token(user.id, settings=Settings(jwt_secret_key=SECRET))
    return user, address, product, variant, inventory, {"Authorization": f"Bearer {token}"}


def test_cart_requires_authentication(client):
    assert client.get("/api/v1/cart").status_code == 401


def test_add_update_remove_and_clear_cart(client, db_session):
    user, address, product, variant, inventory, headers = setup_customer(db_session)
    added = client.post("/api/v1/cart/items", headers=headers, json={"variant_id": variant.id, "quantity": 2})
    assert added.status_code == 200, added.text
    body = added.json()
    assert body["total_quantity"] == 2
    assert body["subtotal_toman"] == 1_000_000
    assert body["items"][0]["available_quantity"] == 10
    item_id = body["items"][0]["id"]

    updated = client.patch(f"/api/v1/cart/items/{item_id}", headers=headers, json={"quantity": 3})
    assert updated.status_code == 200
    assert updated.json()["subtotal_toman"] == 1_500_000

    removed = client.delete(f"/api/v1/cart/items/{item_id}", headers=headers)
    assert removed.status_code == 200
    assert removed.json()["items"] == []

    client.post("/api/v1/cart/items", headers=headers, json={"variant_id": variant.id, "quantity": 1})
    cleared = client.delete("/api/v1/cart", headers=headers)
    assert cleared.status_code == 200
    assert cleared.json()["total_quantity"] == 0


def test_cart_rejects_inactive_variant_and_quantity_above_stock(client, db_session):
    user, address, product, variant, inventory, headers = setup_customer(db_session)
    too_many = client.post("/api/v1/cart/items", headers=headers, json={"variant_id": variant.id, "quantity": 11})
    assert too_many.status_code == 409
    variant.is_active = False
    db_session.commit()
    inactive = client.post("/api/v1/cart/items", headers=headers, json={"variant_id": variant.id, "quantity": 1})
    assert inactive.status_code == 404


def test_checkout_creates_order_snapshots_and_reserves_inventory(client, db_session):
    user, address, product, variant, inventory, headers = setup_customer(db_session)
    add = client.post("/api/v1/cart/items", headers=headers, json={"variant_id": variant.id, "quantity": 2})
    assert add.status_code == 200

    response = client.post("/api/v1/checkout", headers=headers, json={"address_id": address.id})
    assert response.status_code == 201, response.text
    body = response.json()
    order = body["order"]
    assert order["status"] == "pending"
    assert order["subtotal_toman"] == 1_000_000
    assert order["discount_amount_toman"] == 0
    assert order["shipping_cost_toman"] == 70_000
    assert order["total_toman"] == 1_070_000
    assert order["items"][0]["product_name"] == product.name
    assert order["items"][0]["quantity"] == 2

    db_session.refresh(inventory)
    assert inventory.on_hand == 10
    assert inventory.reserved == 2
    assert client.get("/api/v1/cart", headers=headers).json()["items"] == []
    assert client.get("/api/v1/orders", headers=headers).json()[0]["order_number"] == order["order_number"]


def test_checkout_applies_percentage_coupon_and_free_shipping(client, db_session):
    user, address, product, variant, inventory, headers = setup_customer(db_session)
    coupon = Coupon(
        code="WELCOME15",
        discount_type="percentage",
        discount_value=1500,
        minimum_order_amount_toman=500_000,
        usage_limit=10,
        used_count=0,
        is_active=True,
    )
    db_session.add(coupon)
    db_session.commit()
    client.post("/api/v1/cart/items", headers=headers, json={"variant_id": variant.id, "quantity": 10})
    response = client.post(
        "/api/v1/checkout",
        headers=headers,
        json={"address_id": address.id, "coupon_code": "welcome15"},
    )
    assert response.status_code == 201, response.text
    order = response.json()["order"]
    assert order["discount_amount_toman"] == 750_000
    assert order["shipping_cost_toman"] == 0
    assert order["total_toman"] == 4_250_000
    db_session.refresh(coupon)
    assert coupon.used_count == 1
    cancelled = client.post(f"/api/v1/orders/{order['id']}/cancel", headers=headers)
    assert cancelled.status_code == 200
    db_session.refresh(coupon)
    assert coupon.used_count == 0


def test_checkout_rejects_foreign_address_and_empty_cart(client, db_session):
    user, address, product, variant, inventory, headers = setup_customer(db_session)
    empty = client.post("/api/v1/checkout", headers=headers, json={"address_id": address.id})
    assert empty.status_code == 409
    client.post("/api/v1/cart/items", headers=headers, json={"variant_id": variant.id, "quantity": 1})
    foreign_address = client.post("/api/v1/checkout", headers=headers, json={"address_id": 9999})
    assert foreign_address.status_code == 404


def test_order_cancellation_releases_reservation_and_is_idempotent(client, db_session):
    user, address, product, variant, inventory, headers = setup_customer(db_session)
    client.post("/api/v1/cart/items", headers=headers, json={"variant_id": variant.id, "quantity": 3})
    checkout = client.post("/api/v1/checkout", headers=headers, json={"address_id": address.id})
    order = checkout.json()["order"]

    cancelled = client.post(f"/api/v1/orders/{order['id']}/cancel", headers=headers)
    assert cancelled.status_code == 200, cancelled.text
    assert cancelled.json()["status"] == "cancelled"
    db_session.refresh(inventory)
    assert inventory.on_hand == 10
    assert inventory.reserved == 0

    again = client.post(f"/api/v1/orders/{order['id']}/cancel", headers=headers)
    assert again.status_code == 409


def test_customer_cannot_read_another_customers_order(client, db_session):
    user, address, product, variant, inventory, headers = setup_customer(db_session)
    client.post("/api/v1/cart/items", headers=headers, json={"variant_id": variant.id, "quantity": 1})
    checkout = client.post("/api/v1/checkout", headers=headers, json={"address_id": address.id})
    order_id = checkout.json()["order"]["id"]

    other = User(
        full_name="Other Customer",
        email="other-customer@example.com",
        hashed_password=hash_password("correct-horse-battery-123"),
        is_active=True,
        is_admin=False,
    )
    db_session.add(other)
    db_session.commit()
    other_token = create_access_token(other.id, settings=Settings(jwt_secret_key=SECRET))
    response = client.get(f"/api/v1/orders/{order_id}", headers={"Authorization": f"Bearer {other_token}"})
    assert response.status_code == 404


def test_checkout_stock_shortage_rolls_back_order_and_keeps_cart(client, db_session):
    user, address, product, variant, inventory, headers = setup_customer(db_session)
    client.post("/api/v1/cart/items", headers=headers, json={"variant_id": variant.id, "quantity": 4})
    inventory.on_hand = 2
    db_session.commit()

    response = client.post("/api/v1/checkout", headers=headers, json={"address_id": address.id})
    assert response.status_code == 409
    assert client.get("/api/v1/cart", headers=headers).json()["total_quantity"] == 4
    db_session.refresh(inventory)
    assert inventory.reserved == 0


def test_coupon_usage_limit_is_enforced(client, db_session):
    user, address, product, variant, inventory, headers = setup_customer(db_session)
    coupon = Coupon(
        code="ONEUSE",
        discount_type="fixed",
        discount_value=100_000,
        minimum_order_amount_toman=0,
        usage_limit=1,
        used_count=1,
        is_active=True,
    )
    db_session.add(coupon)
    db_session.commit()
    client.post("/api/v1/cart/items", headers=headers, json={"variant_id": variant.id, "quantity": 1})
    response = client.post(
        "/api/v1/checkout", headers=headers,
        json={"address_id": address.id, "coupon_code": "ONEUSE"},
    )
    assert response.status_code == 422
    assert client.get("/api/v1/cart", headers=headers).json()["total_quantity"] == 1


def test_cart_is_private_per_customer(client, db_session):
    user, address, product, variant, inventory, headers = setup_customer(db_session)
    added = client.post("/api/v1/cart/items", headers=headers, json={"variant_id": variant.id, "quantity": 2})
    item_id = added.json()["items"][0]["id"]

    other = User(
        full_name="Private Cart Customer",
        email="private-cart@example.com",
        hashed_password=hash_password("correct-horse-battery-123"),
        is_active=True,
        is_admin=False,
    )
    db_session.add(other)
    db_session.commit()
    other_token = create_access_token(other.id, settings=Settings(jwt_secret_key=SECRET))
    other_headers = {"Authorization": f"Bearer {other_token}"}

    assert client.get("/api/v1/cart", headers=other_headers).json()["items"] == []
    response = client.patch(f"/api/v1/cart/items/{item_id}", headers=other_headers, json={"quantity": 1})
    assert response.status_code == 404
