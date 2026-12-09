# V1.6 — Payment and Order Lifecycle: apply guide

Base: V1.5, migration `d5a7c9e2f410`. New head: `e6b8d0f3a521`.

## Windows / PowerShell

1. Stop the local API server. Use branch `feature/payment-order-lifecycle`.
2. Extract the package contents into the existing repository. Preserve `.env`, `.git`, `.venv` and database backups.
3. For local mock payment only, edit `.env` (not PowerShell commands). Preserve existing secrets:

```dotenv
APP_ENV=development
PAYMENT_PROVIDER=mock
PAYMENT_MOCK_SECRET=<independent random secret, at least 32 characters>
ORDER_PAYMENT_TTL_MINUTES=30
```

Generate the secret using `python -c "import secrets; print(secrets.token_urlsafe(48))"`. Never commit it. The default payment provider is disabled; mock is rejected outside development/test. Do not copy simulated payments into a production database.

4. In the active virtual environment, run the following block. The archive helper reads DATABASE_URL without printing credentials, expects database `coffee_store`, and saves a custom archive outside Git. Set `POSTGRES_BIN` if PostgreSQL is not installed at the standard Windows 18 location. The archive check verifies the TOC, not a full restore. Stop if any command fails.

```powershell
& {
    python scripts/backup_database.py
    if ($LASTEXITCODE -ne 0) { throw 'Backup failed' }
    python -m pytest -q
    if ($LASTEXITCODE -ne 0) { throw 'Tests failed' }
    alembic upgrade head
    if ($LASTEXITCODE -ne 0) { throw 'Migration failed' }
    alembic current
    if ($LASTEXITCODE -ne 0) { throw 'Revision check failed' }
    alembic check
    if ($LASTEXITCODE -ne 0) { throw 'Schema check failed' }
    $env:COFFEE_PG_TEST = '1'
    try {
        python -m pytest -q
        if ($LASTEXITCODE -ne 0) { throw 'PostgreSQL tests failed' }
    } finally { Remove-Item Env:COFFEE_PG_TEST -ErrorAction SilentlyContinue }
}
```

Expected: default 84 passed, 3 skipped; PostgreSQL opt-in 87 passed if the configured DB supports schema creation. The opt-in tests create/drop only fresh random `coffee_qa_...` schemas and do not write to existing public tables. They require a PostgreSQL connection with CREATE SCHEMA permission. Local execution of those tests and migration is still pending. If migration fails on duplicate pending/successful payment rows, reconcile existing data; do not delete payments blindly.

## API flow

1. Register/login; use JWT to create a shipping address (`POST /api/v1/addresses`), add cart items and checkout.
2. `POST /api/v1/orders/{order_id}/payment` creates/reuses an attempt with a server-calculated amount. A zero-total order needs no gateway and finalizes inventory directly.
3. Development only: authenticated owner calls `POST /api/v1/payments/mock/{authority}/simulate` with `{"outcome":"success"}` or `{"outcome":"failure"}`. Submit the returned signed JSON to `POST /api/v1/payments/mock/callback`. There is no real money or browser redirect.
4. Successful verification commits the payment, paid order, reservation fulfillment and sale ledger together. Failed attempts may be retried before the order deadline. Replays do not deduct stock again.
5. Admin: `GET /api/v1/admin/orders`, `PATCH /api/v1/admin/orders/{id}/status` with `processing`, `shipped`, or `delivered` in sequence; `POST /api/v1/admin/orders/{id}/cancel` for pending orders.
6. Expiry: `python -m app.cli expire-orders` or admin `POST /api/v1/admin/orders/expire`. Schedule externally (e.g. every minute) before deployment. Review reported skipped order IDs; unknown or real pending payments are not auto-cancelled. Legacy pending orders receive a 30-minute deadline based on original creation time; they may already be expired. The migration does not cancel them.

## Limitations

- No Iranian PSP has been selected or connected. `PaymentGateway`/`MockGateway` define a local boundary, not a production-ready provider. Real integration requires merchant credentials, provider documentation, authenticated server verification, amount/currency conversion (Toman/Rial as required by provider), redirect/return handling, reconciliation of late or ambiguous transactions, retries and refunds. Never trust a client-reported success.
- Refunds/returns after payment, carrier integration, production SMS, and deployment hardening remain pending. The expiry command is manual unless scheduled externally.
- PostgreSQL concurrency tests are included, but not executed in the package-building environment. No live PSP or production security testing was performed.
