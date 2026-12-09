# Coffee Store — Reference Backend

Professional reference backend for a domestic specialty coffee store operating in Iran.

## Current release: V2.0 — Final Reference Backend

Local verification: `python scripts/apply_v2_0.py` (no new database migration). See [V2.0 apply guide](V2_0_APPLY_GUIDE.md), [release checklist](docs/RELEASE_CHECKLIST.md), [security policy](SECURITY.md) and [deployment guide](docs/DEPLOYMENT.md). GitHub Actions checks a fresh PostgreSQL migration, the full test suite without skipped cases, and a running non-root Docker image. This is the final planned **reference backend**, not a live store. Real PSP/SMS, frontend, actual deployment and independent review remain pending. Production mode blocks checkout and phone signup/OTP requests with disabled providers.

### Technology and architecture
- FastAPI, PostgreSQL, SQLAlchemy 2.x, and Alembic
- Modular monolith with API, service, repository, schema, and model layers
- Integer Toman amounts (`BIGINT`) for catalog and inventory prices
- Product identity separated from purchasable product variants
- Warehouse-based inventory with reservation and movement ledgers
- Email/password and Iranian mobile authentication
- JWT access tokens and rotating opaque refresh tokens
- Database-backed OTP and authentication rate-limit buckets
- Per-customer shopping carts and transactional checkout with inventory reservations
- Order snapshots, coupon discounts, and configurable weight-based shipping

## Admin reporting (V1.8)

Administrator Bearer JWT required for `GET /api/v1/admin/reports/{report}`. Supported reports: `dashboard`, `sales`, `products`, `customers`, `inventory`, `coupons`, `refunds`. Add `format=csv` or `format=xlsx` to export; JSON is the default. Example: `/api/v1/admin/reports/sales?start_date=2026-01-01&end_date=2026-12-31&group_by=month`.

Sales reports group orders by creation date (UTC, Gregorian) and current status. Retained orders are paid, processing, shipped, or delivered; refunded orders are excluded from retained totals. Refund-event reports use refund creation dates. This is not a cash-flow or audited financial statement, and simulated payments are included. The dashboard exposes an estimated merchandise margin only when every retained order has complete cost and item snapshots; unknown historical costs stay null. Shipping charged is not shipping expense. Current inventory value is a catalog-price or current configured unit-cost estimate, not FIFO/weighted-average valuation. Customers are counted without exporting contact details. See [V1.8 apply guide](V1_8_APPLY_GUIDE.md) and [ADR-016](docs/decisions/ADR-016-admin-reporting.md).

Set optional `unit_cost_toman` with `PATCH /api/v1/admin/variants/{variant_id}` (administrator only). It is copied into new order items at checkout; existing orders are not backfilled. No browser-based admin dashboard is provided; this release supplies backend APIs for a future UI.

## API endpoints

### Authentication
- `POST /api/v1/auth/register` — register with exactly one identity: email or phone
- `POST /api/v1/auth/login` — email/password or verified phone/password login
- `POST /api/v1/auth/refresh` — rotate refresh token
- `POST /api/v1/auth/logout` — revoke submitted refresh token
- `GET /api/v1/auth/me` — current authenticated user
- `POST /api/v1/auth/phone/otp/request` — request phone verification or OTP login code
- `POST /api/v1/auth/phone/otp/verify` — verify phone with registration password plus OTP, or complete OTP login for a previously verified phone-only account
- `POST /api/v1/auth/password-reset/request` — request phone password-reset code
- `POST /api/v1/auth/password-reset/confirm` — reset password, verify a phone-only account if needed, revoke refresh sessions and invalidate outstanding OTPs

### Shopping cart, checkout, and customer orders
All endpoints require `Authorization: Bearer <access_token>`:
- `GET /api/v1/cart` — get the current customer's cart
- `POST /api/v1/cart/items` — add a variant and quantity
- `PATCH /api/v1/cart/items/{item_id}` — update quantity
- `DELETE /api/v1/cart/items/{item_id}` — remove an item
- `DELETE /api/v1/cart` — clear the cart
- `POST /api/v1/checkout` — create an order from the cart, apply an optional coupon, calculate shipping, and reserve stock
- `GET /api/v1/orders` — list the current customer's orders
- `GET /api/v1/orders/{order_id}` — retrieve an owned order
- `POST /api/v1/orders/{order_id}/cancel` — cancel a pending order and release its stock reservations


### Payment lifecycle and addresses (V1.6)
- `GET /api/v1/addresses`, `POST /api/v1/addresses`, `PUT /api/v1/addresses/{id}`, `DELETE /api/v1/addresses/{id}` — owned Iranian shipping addresses.
- `POST /api/v1/orders/{id}/payment` — start or reuse a payment attempt (server-calculated amount).
- `POST /api/v1/payments/mock/{authority}/simulate` — development/test only, authenticated order owner.
- `POST /api/v1/payments/mock/callback` — verify signed simulated outcome; no real charge.
- `GET /api/v1/admin/orders`, `PATCH /api/v1/admin/orders/{id}/status`, `POST /api/v1/admin/orders/{id}/cancel`, `POST /api/v1/admin/orders/expire` — admin order workflow.
- `python -m app.cli expire-orders` — one paginated expiry sweep; `expire-orders-worker` runs periodic sweeps in a separate process.

Payments are disabled by default. Mock mode requires an independent secret and a development/test environment. Real Iranian PSP integration and real payment/refund reconciliation remain pending. Simulated full refunds are available in V1.7. See [V1.6 apply guide](V1_6_APPLY_GUIDE.md) and [ADR-014](docs/decisions/ADR-014-payment-order-lifecycle.md).

### Promotions, shipping and refunds (V1.7)
- `GET/POST /api/v1/admin/coupons`, `PUT /api/v1/admin/coupons/{id}` — configure coupons, discount caps, total/per-customer limits and activation windows.
- `GET /api/v1/shipping/methods`, `GET/POST /api/v1/admin/shipping/methods`, `PUT /api/v1/admin/shipping/methods/{id}` — domestic weight-based pricing methods.
- `POST /api/v1/checkout/quote` — advisory, no-write estimate; checkout accepts an optional shipping method code and snapshots the final method and coupon code.
- `POST/GET /api/v1/admin/orders/{id}/refund` and `GET /api/v1/orders/{id}/refund` — audited full mock refunds of paid, unshipped orders; no actual funds move.
- `python -m app.cli expire-orders-worker --interval-seconds 60` — optional supervised maintenance process.

See [V1.7 apply guide](V1_7_APPLY_GUIDE.md) and [ADR-015](docs/decisions/ADR-015-refunds-promotions-shipping.md) for examples and explicit policy limitations.

### Public catalog and health
- `GET /health/live`
- `GET /health/ready`
- `GET /api/v1/products`
- `GET /api/v1/products/{slug}`
- `GET /api/v1/categories`

### Administrative
Send `Authorization: Bearer <access_token>` for an active administrator:
- `GET /api/v1/admin/products`
- `POST /api/v1/admin/products`
- `PATCH /api/v1/admin/products/{product_id}`
- `POST /api/v1/admin/products/{product_id}/variants`
- `PATCH /api/v1/admin/variants/{variant_id}`
- `POST /api/v1/admin/variants/{variant_id}/stock-receipts`
- `POST /api/v1/admin/categories`
- `PATCH /api/v1/admin/categories/{category_id}`
- `GET /api/v1/admin/variants/{variant_id}/inventory`
- `POST /api/v1/admin/variants/{variant_id}/reservations`
- `POST /api/v1/admin/reservations/{reservation_id}/release`
- `POST /api/v1/admin/reservations/{reservation_id}/fulfill`
- `POST /api/v1/admin/variants/{variant_id}/stock-adjustments`
- `POST /api/v1/admin/variants/{variant_id}/stock-returns`
- `GET /api/v1/admin/variants/{variant_id}/movements`

## Inventory rules
- `available = on_hand - reserved`.
- Reservation does not reduce physical `on_hand`; it increases `reserved`.
- Release reverses an active reservation.
- Fulfillment decreases both `reserved` and `on_hand` and records a negative `sale` movement.
- Adjustments cannot make `on_hand` negative or reduce it below `reserved`.
- Returns increase `on_hand` and write a positive `return` movement.
- Inventory write paths use PostgreSQL row-level locking with `SELECT ... FOR UPDATE`.

## Authentication and security
- Passwords are hashed with Argon2.
- Access tokens are short-lived JWTs; refresh tokens are opaque and only their SHA-256 hashes are stored.
- Phone numbers are normalized to `+989xxxxxxxxx`; Persian and Arabic numerals are accepted.
- Phone/password login requires a verified phone number.
- OTP values are single-use, expire, have bounded attempts and resend cooldown, and are stored as HMAC-SHA256 hashes.
- Rate-limit buckets use atomic database upserts and keyed hashes of subject identifiers.
- Password reset revokes all active refresh-token sessions.
- Admin authorization uses the persisted `users.is_admin` flag. Create the first admin interactively with `python -m app.cli create-admin`.

## Setup (PowerShell)

Requirements: Python 3.13+ and PostgreSQL 18 (or a compatible supported PostgreSQL version).

```powershell
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Keep the existing `.env` and `DATABASE_URL`; never overwrite `.env` or commit it. Configure:
- `JWT_SECRET_KEY`: cryptographically random, at least 32 characters.
- `OTP_SECRET_KEY`: a separate cryptographically random secret, at least 32 characters.
- `SMS_PROVIDER=console` only for local development.

Do not use the example placeholder secrets. Generate real secrets before running authentication.

### Migrations

V1.8 migration is `a8d1e4b7c903`, following V1.7 `f7c9e1a4b632`. For an existing V1.7 installation, use the guarded rollout script from the repository root:

```powershell
python scripts/apply_v1_8.py
```

It installs dependencies (including openpyxl), checks revisions, creates an external backup, applies the migration, checks the schema and runs the full SQLite and opt-in PostgreSQL suite once. For a fresh install use the normal `alembic upgrade head` after configuring a new database; the guarded script intentionally expects an existing V1.7 or V1.8 database.

Run the application:

```powershell
uvicorn app.main:app --reload
```

OpenAPI in development: http://127.0.0.1:8000/docs

### Checkout and shipping configuration
- `CHECKOUT_WAREHOUSE_CODE=MAIN` selects the active warehouse from which checkout reserves inventory.
- `SHIPPING_BASE_TOMAN` is the base delivery fee.
- `SHIPPING_PER_KG_TOMAN` is charged for each started kilogram of total cart weight.
- `FREE_SHIPPING_THRESHOLD_TOMAN` makes shipping free when the pre-discount merchandise subtotal reaches the threshold.
- All monetary settings are integer Toman. These are fallback STANDARD rates; admin-managed methods can override them. Set real business rates before enabling checkout.
- Checkout locks inventory rows, creates order-item price/product snapshots, reserves stock, increments a valid coupon's usage count, and clears the cart in one transaction.
- Orders begin `pending`; a verified mock payment fulfills stock and marks the order `paid`. Pending cancellation releases reservations and restores coupon usage. V1.7 adds full simulated pre-shipment refunds that retain coupon usage. Real payment and refund processing remain disabled.

### Local OTP delivery and production SMS
`SMS_PROVIDER=console` is a development-only adapter. It writes the OTP message to the application log so the flow can be tested without purchasing SMS service. It is rejected outside development/test. No SMS vendor has been selected or integrated; implement a provider-specific adapter behind `SmsSender` before production deployment.

### Maintenance
Create the first administrator:

```powershell
python -m app.cli create-admin
```

Remove old OTP records and expired rate-limit buckets periodically:

```powershell
python -m app.cli cleanup-auth-data
```

### Compatibility and downgrade
V1.4 preserves existing email accounts and passwords. The `users.email` column becomes nullable only to allow phone-first accounts. The V1.4 downgrade refuses to run while phone-only users exist; assign an email to every phone-only account before downgrading.

## Verification status

The package-build test suite runs against an isolated SQLite database. PostgreSQL-specific migration and runtime checks must still be run on the target PostgreSQL instance before deployment. A passing SQLite suite does not establish production readiness.

See `docs/BUILD_STATUS.md` and `docs/TESTING.md` for current verification and remaining deployment work.
