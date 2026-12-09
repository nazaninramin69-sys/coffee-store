# V1.7 — Refunds, Promotions, Shipping & Expiry Worker

Base: V1.6 (`e6b8d0f3a521`); target head: `f7c9e1a4b632`.

## Apply on Windows

1. Stop Uvicorn and any running maintenance process. Work on `feature/refunds-promotions-shipping` (create it from the synced V1.6 main only if it does not already exist).
2. Extract the ZIP directly into the existing project folder, replacing matching files. Preserve `.env`, `.git`, `.venv`, and external database backups. No new dependencies or `.env` variables are required. Keep the existing development-only mock payment configuration and independent JWT/OTP/payment secrets.
3. With the virtual environment active and PostgreSQL running, execute from the project root:

```powershell
python scripts/apply_v1_7.py
```

This checks both revisions, creates and list-checks a timestamped backup outside the repo, upgrades to head, checks the live schema, and runs all tests once with `COFFEE_PG_TEST=1` in the child process. It stops on failure. The archive list check is not a full restore test. The six PostgreSQL tests create/drop fresh random `coffee_qa_...` schemas and require CREATE SCHEMA permission; they do not write to existing public tables. Expected target result is `101 passed`, `f7c9e1a4b632 (head)` and `No new upgrade operations detected.` The package build verified **95 passed, 6 skipped** (SQLite); the six PostgreSQL tests and online migration remain to be verified on the target. No actual provider transaction is made.

## Use the new APIs

All paths below have the `/api/v1` prefix. Admin paths require an active administrator JWT. Customer paths require authentication; refund details are owner-only.

### Coupons
- `GET /admin/coupons` (paginated), `POST /admin/coupons`, `PUT /admin/coupons/{id}`.
- Example create/update payload:

```json
{"code":"WELCOME20","discount_type":"percentage","discount_value":2000,"maximum_discount_toman":100000,"minimum_order_amount_toman":500000,"usage_limit":100,"per_user_limit":1,"is_active":true}
```

Percentage units are basis points: 2000 = 20%. Optional start/end timestamps must include an offset. Codes are immutable, case-insensitive, and deactivated rather than deleted. Coupons count at checkout (including pending orders); cancellation releases usage, while full refunds retain usage to discourage repeated promotional abuse. The cap applies before limiting the discount to the merchandise subtotal.

### Shipping
- `GET /shipping/methods` lists active methods. The `STANDARD` method falls back to existing environment settings if no database row is configured.
- `GET /admin/shipping/methods`, `POST /admin/shipping/methods`, `PUT /admin/shipping/methods/{id}`.
- Example method:

```json
{"code":"EXPRESS","name":"Express delivery","base_toman":90000,"per_kg_toman":30000,"max_weight_grams":5000,"free_threshold_toman":null,"is_active":true}
```

These rates are examples only, not carrier quotations. Create `STANDARD` to replace the fallback, then update it by ID. Rates are integer Toman, charging base + each started kilogram. Free threshold uses pre-discount subtotal; null means no free shipping. Only domestic Iranian addresses are supported. No carrier network or tracking integration is provided.

- `POST /checkout/quote` accepts the same payload as checkout: `address_id`, optional `coupon_code`, optional `shipping_method_code`. It estimates totals without consuming coupons or reserving stock. Checkout recalculates and validates under database locks and persists method/name and coupon code snapshots. Older orders may have null snapshots.

### Full simulated refunds
- `POST /admin/orders/{id}/refund` with `{"reason":"Customer cancellation before shipment"}`.
- `GET /admin/orders/{id}/refund` shows the audit record; `GET /orders/{id}/refund` exposes a reduced owner-only view.
- Only `paid`/`processing` orders with a verified successful mock payment and consistent sale/reservation audit can be refunded. A refund returns the full amount (including shipping) in the simulation, restores inventory via compensating `return` ledger entries, and records the administrator, reason, amount and reference. All database changes commit atomically. Repeat calls return the original record; the original fulfilled reservations remain historical evidence. Refunds after shipment, partial refunds, free orders, physical returns and real PSP refunds require separate workflows. Mock operations are unavailable outside development/test. No money moves.

### Automatic expiration

The one-off command scans every expired-order page (including beyond orders needing reconciliation):

```powershell
python -m app.cli expire-orders
```

To run continuously in a separate terminal/process (optional for local development):

```powershell
python -m app.cli expire-orders-worker --interval-seconds 60
```

Stop with Ctrl+C. In deployment supervise one worker with restart and logging. Unknown provider attempts and inconsistent reservations are skipped and logged for reconciliation. The worker is **not** launched automatically with Uvicorn. The admin expiry API accepts `limit` and `after_id` and returns `next_after_id` for paging.

## Remaining production work

A real Iranian payment gateway, provider-specific refund/reconciliation workflow, production SMS, physical returns, carrier integration, configurable business policies, operational reporting, and deployment/security review remain pending. Do not treat simulated refunds or payments as real financial transactions. Avoid downgrading after refunds have been recorded: the downgrade drops their audit table and snapshots but cannot reverse historical inventory movements or payment state. Restore a verified backup or plan a forward corrective migration instead.
