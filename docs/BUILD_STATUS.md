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

## V1.3 — Authentication and Authorization

- [x] Email/password registration and login
- [x] Argon2 password hashing
- [x] Short-lived JWT access tokens
- [x] Opaque refresh tokens stored as SHA-256 hashes
- [x] Refresh token rotation and logout revocation
- [x] Current-user endpoint
- [x] Admin authorization based on persisted `is_admin` flag
- [x] Interactive first-admin CLI command
- [x] Refresh-token migration `b7c2d9e41a60`
- [x] Automated suite: 47 tests pass in isolated SQLite (local verification)
- [ ] Apply V1.3 migration and verify `alembic check` against PostgreSQL
- [ ] Phone OTP and SMS provider integration (deferred pending provider selection)
- [ ] Email verification, password reset, and authentication rate limiting
- [ ] Production security review

## Important security notes

- Admin endpoints now require a Bearer JWT for an active user with `is_admin=true`; the old shared admin API key is no longer used.
- Configure a random `JWT_SECRET_KEY` outside source control.
- The first administrator is provisioned interactively with `python -m app.cli create-admin`.
- This release is not production-ready until PostgreSQL migration/integration checks, rate limiting, recovery flows, and a security review are complete.

## Later phases

- [ ] Phone OTP and SMS integration
- [ ] Email verification and password reset
- [ ] Cart and checkout
- [ ] Order creation and order lifecycle APIs
- [ ] Payment lifecycle and provider integration
- [ ] Coupons, tax, shipping, and refunds
- [ ] PostgreSQL integration and concurrency tests
- [ ] CI/CD and deployment hardening
