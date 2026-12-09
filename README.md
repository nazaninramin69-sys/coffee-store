# Coffee Store — Reference Backend

Professional reference backend for a domestic specialty coffee store operating in Iran.

## Current release: V1.4 — Phone Authentication and Security

### Technology and architecture
- FastAPI, PostgreSQL, SQLAlchemy 2.x, and Alembic
- Modular monolith with API, service, repository, schema, and model layers
- Integer Toman amounts (`BIGINT`) for catalog and inventory prices
- Product identity separated from purchasable product variants
- Warehouse-based inventory with reservation and movement ledgers
- Email/password and Iranian mobile authentication
- JWT access tokens and rotating opaque refresh tokens
- Database-backed OTP and authentication rate-limit buckets

## API endpoints

### Authentication
- `POST /api/v1/auth/register` — register with email, phone, or both
- `POST /api/v1/auth/login` — email/password or verified phone/password login
- `POST /api/v1/auth/refresh` — rotate refresh token
- `POST /api/v1/auth/logout` — revoke submitted refresh token
- `GET /api/v1/auth/me` — current authenticated user
- `POST /api/v1/auth/phone/otp/request` — request phone verification or OTP login code
- `POST /api/v1/auth/phone/otp/verify` — verify phone or complete OTP login
- `POST /api/v1/auth/password-reset/request` — request phone password-reset code
- `POST /api/v1/auth/password-reset/confirm` — reset password and revoke refresh sessions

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

The current database revision before V1.4 is `b7c2d9e41a60`. The V1.4 migration is `c4f8a91d2e70`.

Create and verify a fresh PostgreSQL backup first. Then run:

```powershell
pytest -q
alembic current
alembic heads
alembic upgrade head
alembic current
alembic check
pytest -q
```

Run the application:

```powershell
uvicorn app.main:app --reload
```

OpenAPI in development: http://127.0.0.1:8000/docs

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
