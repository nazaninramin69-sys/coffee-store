# V1.5 Apply Guide — Shopping Cart and Checkout

V1.5 adds persistent customer carts and transactional checkout. Do not edit or rewrite prior Alembic revisions.

## Included migration

- Revision: `d5a7c9e2f410`
- Parent: `c4f8a91d2e70`
- Creates `carts` and `cart_items` with customer ownership, cascade behavior, quantity checks, and uniqueness constraints.

## Before applying

1. Activate the existing virtual environment.
2. Confirm the V1.4 source branch is clean and create a fresh PostgreSQL backup.
3. Confirm `alembic current` is `c4f8a91d2e70`.
4. Configure the checkout warehouse and shipping policy in `.env`:

```env
CHECKOUT_WAREHOUSE_CODE=MAIN
SHIPPING_BASE_TOMAN=50000
SHIPPING_PER_KG_TOMAN=20000
FREE_SHIPPING_THRESHOLD_TOMAN=5000000
```

All monetary settings are integer Toman. Adjust them for the actual store before exposing checkout to customers.

## Apply and verify

```powershell
python -m pip install -r requirements.txt
pytest -q
alembic current
alembic heads
alembic upgrade head
alembic current
alembic check
pytest -q
```

Expected head: `d5a7c9e2f410`.

## API

All cart, checkout, and order endpoints require a customer Bearer access token.

- `GET /api/v1/cart`
- `POST /api/v1/cart/items` — `{ "variant_id": 1, "quantity": 2 }`
- `PATCH /api/v1/cart/items/{item_id}` — `{ "quantity": 3 }`
- `DELETE /api/v1/cart/items/{item_id}`
- `DELETE /api/v1/cart`
- `POST /api/v1/checkout` — `{ "address_id": 1, "coupon_code": "OPTIONAL" }`
- `GET /api/v1/orders`
- `GET /api/v1/orders/{order_id}`
- `POST /api/v1/orders/{order_id}/cancel`

## Business behavior

- Cart contents do not reserve stock. Checkout rechecks stock and reserves from the configured warehouse.
- The order stores address, product, variant, and price snapshots.
- Coupon percentages are basis points (1500 = 15%); fixed discounts are Toman.
- Shipping is base fee plus a per-started-kilogram fee. Free shipping is based on merchandise subtotal before coupon discount.
- Orders remain pending. Only pending orders can be cancelled; cancellation releases active reservations and restores coupon usage capacity.
- Payment gateway integration, payment confirmation, fulfillment, and shipping-provider integration are not included in V1.5.

## PostgreSQL verification limitation

SQLite tests do not verify PostgreSQL row-lock behavior. Run parallel checkout tests against PostgreSQL before production deployment.
