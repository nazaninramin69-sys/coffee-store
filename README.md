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

Public:
- `GET /health/live`
- `GET /health/ready`
- `GET /api/v1/products`
- `GET /api/v1/products/{slug}`
- `GET /api/v1/categories`

Administrative (send `X-Admin-API-Key`):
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
`ADMIN_API_KEY` is a temporary bootstrap mechanism for local admin APIs. Configure a long random secret outside source control. It is not a replacement for end-user authentication, JWT/session management, roles, or a full authorization system. Do not expose this bootstrap-key setup as a public production admin system.

## Setup (PowerShell)
Requirements: Python 3.13+, PostgreSQL 18 (or a compatible supported PostgreSQL version).

```powershell
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Keep the existing `.env` and `DATABASE_URL`; add `ADMIN_API_KEY` if it is not already configured. Never overwrite `.env` or commit it.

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
