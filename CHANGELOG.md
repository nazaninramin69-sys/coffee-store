## V1.9 — Deployment & Security Baseline

## V2.0 — Final reference backend and QA

- Require one registration identity; require the registration password for first phone verification. OTP login requires prior phone verification. Phone-only password reset can recover an unverified account and invalidates outstanding OTPs. Legacy dual identities retain email login but phone flows require ownership review.
- Serialize password login, refresh rotation and reset by locking the user first; lock refresh rows on logout.
- Disable new checkout/payment and phone signup/OTP requests in production when providers are disabled.
- Add eight regression/end-to-end tests, two opt-in PostgreSQL authentication race tests, a fail-on-skips release test gate, Docker liveness smoke check and final release/security documentation.
- No migration; head remains `a8d1e4b7c903`. Build: 130 tests passed, nine PostgreSQL cases skipped. Expected full suite: 139 passed.
- Reference scope only: real PSP/SMS, verified email and identity linking, production deployment, frontend and independent security review remain pending.

- Production startup guards for environment, secrets, database credentials, allowed hosts, CORS and simulated providers.
- HTTP correlation IDs, generic internal errors, redacted validation responses, security headers, structured application logs and schema-aware readiness.
- Configurable PostgreSQL pool and connection timeouts; separate runtime/test dependencies.
- Non-root Docker image, local-only dev Compose, production-configured staging API/worker/one-shot migration service, HTTPS proxy and operations documentation.
- GitHub Actions PostgreSQL migration/test and image validation jobs, optional CI-gated manual GHCR image publication.
- No database migration or changes to the ten prior revisions. Local apply helper checks existing head and schema then runs tests.
- Verification: 122 non-PostgreSQL tests passed in this environment, 7 PostgreSQL cases skipped; full target total expected 129. Docker/CI/actual server deployment not executed here.

## V1.8 — Admin Reporting & Cost Snapshots

- Administrator-only dashboard, daily/monthly/yearly sales, product rankings including unsold items, customer activity, current inventory valuation and low-stock filtering, coupon and refund reporting.
- Date windows, bounded pagination, UTF-8 CSV and native XLSX exports with formula-injection protection; cost fields remain administrator-only.
- Optional catalog unit cost copied at checkout into the order item; unknown legacy costs are never inferred from today's prices.
- Migration `a8d1e4b7c903` adds nullable cost columns, non-negative checks and date indexes; all nine preceding migrations preserved byte-for-byte.
- Package verification: 103 SQLite tests passed, 7 PostgreSQL tests skipped (including one new UTC and large-value test). PostgreSQL upgrade SQL generated; full target run expected to yield 110 passed.
- Reporting is order-cohort based, not cash flow. Estimated merchandise margin excludes actual shipping, taxes, fees and overhead. Real PSP/SMS and production deployment remain pending.

## V1.7 — Refunds, Promotions, Shipping & Expiry Worker

- Admin coupon creation/update/listing, per-customer limits and maximum discounts.
- Named shipping methods, optional weight ceilings and free-shipping thresholds, checkout quotes and immutable order snapshots.
- Admin-only full mock refunds of paid/unshipped orders, compensating stock returns and immutable refund audits; no real financial movement.
- Paginated periodic expiry worker, preserving unresolved payments for reconciliation.
- Migration `f7c9e1a4b632`, guarded local rollout script, 11 new SQLite tests and 3 new opt-in PostgreSQL concurrency tests.
- Package verification: 95 passed, 6 PostgreSQL tests skipped; offline PostgreSQL upgrade SQL generated. Target migration, schema check, and 101-test full run remain pending.
- Limitations: real PSP and SMS, partial/physical/post-shipment refunds, zero-total reversal, carrier integration, and production deployment remain pending.

## V1.6 — Payment and Order Lifecycle

- Payment deadlines, unique gateway authorities and one open/successful attempt per order.
- Opt-in development-only mock gateway, signed callback, replay-safe transactional payment/stock fulfillment.
- Pending cancellation and expiry, coupon restoration, admin order state transitions.
- Customer address CRUD with Iranian phone/postal-code normalization.
- Protected order reservations from direct manual fulfillment/release.
- Migration `e6b8d0f3a521`, backup helper, 11 new automated tests and 3 opt-in PostgreSQL concurrency tests.
- Verification: 84 SQLite tests passed; PostgreSQL tests skipped here; offline PostgreSQL SQL generated. Real PSP, refunds, deployment and live database verification pending.

## V1.5 — Shopping Cart and Checkout

### Added
- One persistent shopping cart per customer with add, update, remove, and clear operations.
- Cart validation for active products/variants, configured checkout warehouse availability, and bounded quantities.
- Authenticated customer checkout using an owned saved address.
- Transactional order creation with immutable product/variant/price snapshots.
- Inventory row locks and active inventory reservations created atomically with the order.
- Percentage and fixed coupon application with validity dates, minimum subtotal, and usage-limit enforcement.
- Configurable integer-Toman shipping: base fee plus each started kilogram, with a free-shipping merchandise-subtotal threshold.
- Customer order listing, detail, and pending-order cancellation with reservation release and coupon usage restoration.
- Alembic migration `d5a7c9e2f410` for carts and cart items.
- Automated API tests for cart ownership, stock checks, checkout totals, coupons, reservations, and cancellation.

### Scope and limitations
- Orders are created in `pending` state. Payment gateway integration, payment confirmation, automatic fulfillment, shipping-provider integration, and admin order workflows are subsequent phases.
- Checkout reserves from the warehouse configured by `CHECKOUT_WAREHOUSE_CODE` (default `MAIN`).
- Free shipping is determined from the merchandise subtotal before coupon discount.

### Configuration
- `CHECKOUT_WAREHOUSE_CODE`
- `SHIPPING_BASE_TOMAN`
- `SHIPPING_PER_KG_TOMAN`
- `FREE_SHIPPING_THRESHOLD_TOMAN`

### Verification
- The complete automated suite is run against isolated SQLite.
- PostgreSQL migration execution and row-lock concurrency checks must be run on the target database before deployment.

# Changelog

Notable changes to the Coffee Store backend are documented here.

## V1.2 — Inventory Operations

This release extends the V1/V1.1 inventory foundation with reservation lifecycle and audited stock operations.

### Added
- Inventory balance read endpoint by variant and warehouse.
- Stock reservation endpoint. Reservation changes `reserved`, not physical `on_hand`.
- Reservation release endpoint. Only active reservations can be released.
- Reservation fulfillment endpoint. Fulfillment decreases both `reserved` and `on_hand`, and appends a negative `sale` movement in the same transaction.
- Stock adjustment endpoint using a signed non-zero delta; it cannot make `on_hand` negative or reduce it below `reserved`.
- Customer return receipt endpoint with a positive `return` movement.
- Paginated inventory movement history.
- Database-backed unique references for inventory movements and reservations to prevent duplicate operations.
- PostgreSQL row-level locking (`SELECT ... FOR UPDATE`) on inventory and reservation rows touched by write operations.
- Automated tests for reservation, release, fulfillment, insufficient stock, adjustments, returns, history, authorization, and duplicate references.

### Inventory semantics
- `on_hand`: physical units in the warehouse.
- `reserved`: physical units allocated to active orders/reservations.
- `available`: `on_hand - reserved`.
- Reservations are recorded in `inventory_reservations`, not `inventory_movements`.
- Physical receipts, adjustments, returns, and sale fulfillment are recorded in `inventory_movements`.
- A sale is represented by fulfilling an active reservation. There is no unreserved direct-sale endpoint in this release.

### Database
- Alembic revision: `a81d6e4c9f20`
- Parent revision: `9c4e7a1b2d60`
- Creates `inventory_reservations` and adds a unique constraint on `(inventory_id, reference_code)` for movement idempotency.
- The migration checks for duplicate non-null movement references before applying the constraint.
- The migration does not change existing inventory quantities or existing receipt rows.

### Verification notes
- The current automated suite reports 36 passing tests using isolated in-memory SQLite.
- The V1.2 migration has been applied to the project owner's PostgreSQL database.
- `alembic check` reports no new upgrade operations.
- Manual API checks have been performed for inventory balance, reservation, release, fulfillment, stock adjustment, returns, and movement history.
- PostgreSQL concurrency behavior under parallel requests has not yet been verified.
- SQLite does not provide PostgreSQL's row-level `FOR UPDATE` behavior; concurrency must be tested against PostgreSQL before production use.

## V1.1 — Admin Catalog Management

This release builds on V1 without changing the database schema or adding an Alembic revision.

### Added
- Protected administrative product listing, creation, update, and deactivation.
- Protected variant creation, update, and deactivation.
- Protected category creation and update.
- Stock receipt workflow that updates inventory and writes an inventory movement in one transaction.
- Temporary bootstrap admin API key guard (`ADMIN_API_KEY`).
- API tests for authorization, product/category writes, conflicts, and stock receipt.

### Not included
- Customer authentication, JWT/session lifecycle, OTP delivery, or role-based access control (RBAC).
- General stock adjustments, reservations, sale deductions, returns, or multi-warehouse transfer workflows at the time of V1.1.
- Hard deletion of products, variants, or categories.

### Database
No migration was added in V1.1. The V1 migration `9c4e7a1b2d60` had to be applied first.


## V1.3 — Authentication and Authorization

### Added
- Email/password registration and login with Argon2 password hashing.
- Short-lived JWT access tokens and opaque refresh tokens.
- Refresh-token rotation and logout revocation; only SHA-256 token hashes are persisted.
- Authenticated current-user endpoint.
- Role-based admin authorization using the persisted `users.is_admin` flag.
- Interactive CLI command to provision the first administrator.
- Alembic migration `b7c2d9e41a60` for refresh-token sessions.

### Security notes
- Configure a random `JWT_SECRET_KEY` of at least 32 characters.
- Access tokens expire after 15 minutes by default; refresh tokens expire after 30 days.
- The former shared admin API key has been removed from admin authorization.
- Phone OTP and SMS delivery are deferred until an SMS provider is selected.
- Rate limiting, email verification, password reset, and production security review remain future hardening tasks.


## V1.4 — Phone Authentication and Security

### Added
- Iranian mobile number normalization to canonical `+989xxxxxxxxx` format, including Persian and Arabic digit input.
- Phone-only registration while preserving existing email-based accounts and login.
- Phone/password login gated by successful phone verification.
- Phone OTP flows for phone verification and passwordless login.
- Phone-based password reset that revokes all active refresh-token sessions.
- HMAC-SHA256 OTP hashing with a dedicated `OTP_SECRET_KEY` (or JWT secret fallback).
- OTP expiry, resend cooldown, single-use codes, and maximum verification attempts.
- Database-backed rate-limit bucket tracking for registration, login, refresh, logout, OTP, and password-reset endpoints.
- Development-only console SMS sender interface; production SMS delivery requires a provider-specific adapter.
- PostgreSQL migration `c4f8a91d2e70` for optional email, phone identity, OTP records, and rate-limit buckets.

### Security and compatibility
- Existing email/password accounts and refresh-token sessions remain compatible.
- Existing email values are preserved; email is nullable only for phone-first accounts.
- Phone numbers are unique after canonical normalization.
- OTP codes are never returned by API responses and are stored only as keyed hashes.
- Rate-limit subject identifiers are stored as keyed hashes rather than raw phone numbers or IP addresses.
- The development console sender logs OTP messages and must not be enabled in production.
- Production SMS gateway integration, trusted-proxy configuration, and external security review remain deployment tasks.

### API endpoints
- `POST /api/v1/auth/phone/otp/request`
- `POST /api/v1/auth/phone/otp/verify`
- `POST /api/v1/auth/password-reset/request`
- `POST /api/v1/auth/password-reset/confirm`

### Verification
- Automated and PostgreSQL integration checks must be run after applying this migration.
