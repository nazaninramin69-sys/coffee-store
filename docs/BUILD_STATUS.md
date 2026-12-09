# Build Status

## V1 — Catalog and Inventory Foundation

- [x] Product/ProductVariant separation
- [x] Warehouse-based inventory model and movement ledger
- [x] Integer Toman amounts
- [x] Public read-only catalog API
- [x] PostgreSQL catalog migration `9c4e7a1b2d60`

## V1.1 — Admin Catalog Management

- [x] Product, variant, and category administration
- [x] Stock receipt workflow with movement ledger
- [x] Temporary shared admin API key (historical; superseded in V1.3)

## V1.2 — Inventory Operations

- [x] Inventory balance endpoint
- [x] Reservations, release, and fulfillment
- [x] Stock adjustments and returns
- [x] Paginated movement history and idempotency guards
- [x] Inventory migration `a81d6e4c9f20`
- [ ] Verify PostgreSQL concurrency behavior with parallel reservation/fulfillment requests

## V1.3 — Email Authentication and Authorization

- [x] Email/password registration and login
- [x] Argon2 password hashing
- [x] Short-lived JWT access tokens
- [x] Opaque refresh tokens stored as SHA-256 hashes
- [x] Refresh token rotation and logout revocation
- [x] Current-user endpoint
- [x] Admin authorization based on persisted `is_admin` flag
- [x] Interactive first-admin CLI command
- [x] Refresh-token migration `b7c2d9e41a60`
- [x] 47 automated tests passed on isolated SQLite
- [x] Project owner's PostgreSQL migration, schema check, and manual API verification

## V1.4 — Phone Authentication and Security

- [x] Iranian mobile normalization (Persian/Arabic digits and common domestic/international formats)
- [x] Phone-first registration while preserving existing email accounts
- [x] Phone/password login after phone verification
- [x] OTP phone verification
- [x] Passwordless phone OTP login
- [x] Phone-based password reset and refresh-session revocation
- [x] OTP HMAC hashing, expiry, attempt limit, single-use behavior, and resend cooldown
- [x] Atomic database-backed authentication rate-limit buckets
- [x] Development-only console SMS sender interface
- [x] OTP and rate-limit cleanup CLI command
- [x] Migration `c4f8a91d2e70`
- [x] Package suite: 62 tests passed on isolated SQLite
- [x] PostgreSQL migration SQL generated successfully in offline mode for review
- [x] Apply V1.4 migration and run `alembic check` on the target PostgreSQL database
- [ ] Run V1.4 API and concurrency checks against PostgreSQL
- [ ] Select and integrate a production SMS provider
- [ ] Configure trusted proxy IP handling when deployed behind a reverse proxy
- [ ] External production security review

## V1.5 — Shopping Cart and Checkout

- [x] One persistent cart per customer
- [x] Add, update, remove, and clear cart items
- [x] Validate active variants and available stock
- [x] Authenticated checkout using an address owned by the customer
- [x] Immutable order-item snapshots
- [x] Transactional stock reservations with PostgreSQL row locks
- [x] Percentage and fixed coupon validation and usage limits
- [x] Configurable integer-Toman, weight-based shipping and free-shipping threshold
- [x] Customer order list and detail endpoints
- [x] Pending-order cancellation releases stock reservations
- [x] Migration `d5a7c9e2f410`
- [x] Automated cart and checkout API tests — 73 total project tests passed on isolated SQLite
- [x] Generate PostgreSQL DDL for V1.5 migration `d5a7c9e2f410` in offline mode
- [ ] Apply V1.5 migration and run `alembic check` on the target PostgreSQL database
- [ ] Verify concurrent checkout/reservation behavior against PostgreSQL
- [ ] Payment gateway integration and payment-driven fulfillment (next release)
- [ ] Shipping-provider integration and admin order operations

## Important security notes

- Admin endpoints require a Bearer JWT for an active user with `is_admin=true`.
- Configure separate random `JWT_SECRET_KEY` and `OTP_SECRET_KEY` values outside source control.
- The first administrator is provisioned interactively with `python -m app.cli create-admin`.
- `SMS_PROVIDER=console` is development-only and logs OTP messages; never use it in production.
- Rate-limit buckets use fixed time windows and atomic database upserts. Run `python -m app.cli cleanup-auth-data` periodically.
- Password reset revokes refresh sessions. Already-issued access JWTs remain valid until their short expiry.
- This project is not production-ready until the remaining PostgreSQL, SMS-provider, proxy, and independent security checks are complete.

## Later phases

- [ ] Payment gateway integration and payment-driven order fulfillment
- [ ] Shipping-provider integration and admin order operations
- [ ] Tax, refunds, and advanced coupon administration
- [ ] PostgreSQL inventory and checkout concurrency tests
- [ ] CI/CD and deployment hardening

## V1.6 — Payment and Order Lifecycle

- [x] Development-only mock payment and signed callbacks
- [x] Atomic payment/stock fulfillment, retry, cancellation, expiry command
- [x] Admin order transitions and customer address CRUD
- [x] Migration `e6b8d0f3a521` and offline PostgreSQL SQL generation
- [x] 84 SQLite tests passed
- [ ] Apply migration and run schema check on target PostgreSQL
- [ ] Execute 3 opt-in PostgreSQL checkout/payment concurrency tests
- [ ] Select and integrate real Iranian PSP, reconciliation and refunds
- [ ] Configure recurring expiry maintenance and production deployment


## V1.7 — Refunds, promotions, shipping and expiry worker

- [x] Coupon administration, capped discounts and per-customer limits
- [x] Shipping method administration, checkout quote and persisted snapshots
- [x] Full simulated refunds before shipment with stock compensation and audit
- [x] Standalone periodic expiration worker and bounded page scans
- [x] Migration `f7c9e1a4b632`, offline PostgreSQL SQL generation and guarded rollout helper
- [x] 95 SQLite tests passed; 6 PostgreSQL cases collected but skipped during build
- [ ] Apply V1.7 migration, schema check, and all 101 tests on target PostgreSQL
- [ ] Supervise expiry worker in deployment
- [ ] Real PSP refunds/reconciliation, partial/physical returns and zero-total reversal
- [ ] Production SMS, carrier integration, reporting, CI/CD and external security review

Project owner reported 87 successful V1.6 tests and 101 successful V1.7 tests. Raw V1.7 migration output was not supplied. The local mock gateway does not transfer funds.


## V1.8 — Admin Reporting & Cost Snapshots

- [x] Admin-only dashboard and sales series by UTC day/month/year
- [x] Product rankings, customer purchasing activity, inventory and low stock, coupon usage and refund events
- [x] Native XLSX and UTF-8 CSV export, pagination and formula-safe cells
- [x] Optional unit cost in admin catalog, immutable checkout cost snapshots and incomplete-cost indicators
- [x] Migration `a8d1e4b7c903`, offline PostgreSQL upgrade SQL and guarded rollout script
- [x] 103 SQLite tests passed, 7 PostgreSQL cases collected/skipped
- [ ] Target PostgreSQL migration, schema check and all 110 tests
- [ ] Production PSP/SMS, reconciliation, returns, deployment, independent security review and frontend


## V1.9 — Deployment & security baseline

- [x] Startup configuration safeguards, HTTP headers, validation redaction, request correlation and JSON application logs
- [x] Production schema-aware readiness and database connection pool tuning
- [x] Non-root Dockerfile and separate production-configured staging Compose / expiry worker
- [x] GitHub Actions clean PostgreSQL migration, tests and image verification definitions
- [x] CI-gated manual GHCR publication definition and operations guide
- [x] No schema change; ten existing migrations preserved
- [x] 122 non-PostgreSQL tests passed; 7 PostgreSQL cases skipped in build environment
- [ ] Verify 129 tests and schema on target PostgreSQL; execute GitHub Actions/Docker jobs
- [ ] Real PSP and SMS, full operational/security review, restore drill, real deployment, frontend


## V2.0 — Final reference release and QA

- [x] Final identity activation hardening and serialized refresh/reset; legacy identity compatibility policy documented
- [x] Disabled-provider checkout/payment and phone registration/OTP guards
- [x] End-to-end mock purchase, refund and reporting regression; 130 non-PostgreSQL tests passed
- [x] Nine opt-in PostgreSQL cases collected (seven prior, two new auth concurrency cases), no migration change
- [x] Guarded rollout/test gate, CI Docker liveness check, release checklist and security policy
- [ ] Owner runs 139 tests with zero skips and confirms schema check; final PR and CI checks
- [ ] Real provider integration, identity review, external security review, restore drill, deployment, frontend

The owner reported 129 V1.9 tests successful. V2.0 PostgreSQL, Docker and CI have not been independently executed during package creation. See [final release checklist](RELEASE_CHECKLIST.md) for current evidence and the remaining go-live gates; earlier version sections are historical.
