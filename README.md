# Coffee Store — Reference Backend

Professional reference backend for a domestic specialty coffee store operating in Iran.

## Current release: V1.2 — Inventory Operations

### Architecture and business decisions
- FastAPI + PostgreSQL + SQLAlchemy 2.x + Alembic
- Modular Monolith with API, service, repository, schema, and model layers
- Internal currency: integer Toman only (`BIGINT`)
- Product identity is separate from purchasable ProductVariant
- Variant options: package weight (grams) + grind type
- Inventory is tracked per warehouse and variant
- `available = on_hand - reserved`
- Inventory reservations track allocations; inventory movements track physical stock changes
- Public catalog reads are unauthenticated; administrative writes require a configured bootstrap API key

## Endpoints

Authentication:
- `POST /api/v1/auth/register`
- `POST /api/v1/auth/login`
- `POST /api/v1/auth/refresh`
- `POST /api/v1/auth/logout`
- `GET /api/v1/auth/me`

Public:
- `GET /health/live`
- `GET /health/ready`
- `GET /api/v1/products`
- `GET /api/v1/products/{slug}`
- `GET /api/v1/categories`

Administrative (send `Authorization: Bearer <access_token>` for an administrator account):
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
- Reservation does not reduce physical `on_hand`; it increases `reserved`.
- Release reverses an active reservation.
- Fulfillment decreases `reserved` and `on_hand`, and records a negative `sale` movement.
- Adjustments use a signed delta and cannot make `on_hand` negative or less than `reserved`.
- Returns increase `on_hand` and write a positive `return` movement.
- Reservation and movement reference codes are unique per inventory to guard against duplicate requests.
- PostgreSQL write paths lock affected inventory rows with `SELECT ... FOR UPDATE`.

## Security note
Authentication uses email/password credentials, Argon2 password hashing, short-lived JWT access tokens, and rotating opaque refresh tokens stored as hashes. Admin endpoints require an authenticated active user with `is_admin=true`. Create the first administrator using `python -m app.cli create-admin`.

## Setup (PowerShell)
Requirements: Python 3.13+, PostgreSQL 18 (or a compatible supported PostgreSQL version).

```powershell
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Keep the existing `.env` and `DATABASE_URL`; add a random `JWT_SECRET_KEY` of at least 32 characters. Never overwrite `.env` or commit it.

Run tests before applying the migration:

```powershell
pytest -q
alembic current
alembic heads
```

V1.2 migration:
- Revision: `a81d6e4c9f20`
- Parent: `9c4e7a1b2d60`

After creating a fresh PostgreSQL backup and confirming the current revision is `9c4e7a1b2d60`, apply:

```powershell
alembic upgrade head
alembic current
alembic check
pytest -q
```

Run the application:

```powershell
uvicorn app.main:app --reload
```

OpenAPI: http://127.0.0.1:8000/docs

Automated tests run in an isolated SQLite database. PostgreSQL locking and migration behavior must be verified against PostgreSQL before production.


## Authentication

- `POST /api/v1/auth/register` creates a customer account using full name, email, and password.
- `POST /api/v1/auth/login` returns an access token and refresh token.
- `POST /api/v1/auth/refresh` rotates a refresh token; the previous token is revoked.
- `POST /api/v1/auth/logout` revokes the submitted refresh token.
- `GET /api/v1/auth/me` returns the authenticated user.
- Admin endpoints require a JWT belonging to an active user with `is_admin=true`.

Passwords are hashed with Argon2. Access tokens expire after 15 minutes by default; refresh tokens expire after 30 days by default. Refresh token values are never stored in plaintext. Configure `JWT_SECRET_KEY` with a cryptographically random secret.

Create the first administrator interactively after applying migrations:

```powershell
python -m app.cli create-admin
```

This release uses email/password authentication. Phone OTP and SMS provider integration are intentionally deferred until an SMS provider is selected.
