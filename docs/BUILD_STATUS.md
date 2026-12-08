# Build Status

## V1 — Catalog and Inventory Foundation

- [x] Product/ProductVariant separation
- [x] Warehouse-based inventory model
- [x] Inventory movement ledger model
- [x] Integer Toman ORM fields
- [x] Public read-only catalog API
- [x] Repository/service/API layers for catalog reads
- [x] PostgreSQL migration authored and applied locally (`9c4e7a1b2d60`)
- [x] `alembic check` reported no new upgrade operations after V1
- [x] Initial SQLite automated tests passed

## V1.1 — Admin Catalog Management

- [x] Product create/update/deactivate endpoints
- [x] Product variant create/update/deactivate endpoints
- [x] Category create/update endpoints
- [x] Stock receipt updates inventory and writes a movement in one transaction
- [x] Temporary bootstrap admin API key guard
- [x] Product/catalog/admin tests passed in isolated SQLite

## V1.2 — Inventory Operations

- [x] Inventory balance read endpoint
- [x] Reservation creation and reference uniqueness
- [x] Reservation release
- [x] Reservation fulfillment and sale movement
- [x] Signed stock adjustment with reserved-stock guard
- [x] Customer return receipt
- [x] Paginated movement history
- [x] Unique inventory movement references
- [x] PostgreSQL row-level locking added to write paths
- [x] V1.2 migration `a81d6e4c9f20` applied to the owner's PostgreSQL database
- [x] `alembic check` reports no new upgrade operations
- [x] Manual API checks performed for inventory balance, reservation, release, fulfillment, adjustment, return, and movement history
- [x] Automated suite: 36 tests pass in isolated SQLite
- [ ] Verify PostgreSQL concurrency behavior with parallel reservation/fulfillment requests

## Security limitations

The bootstrap admin API key is an interim control for local development. It is not end-user authentication, role-based access control (RBAC), or a production-ready admin system.

Complete authentication and authorization before deployment. Do not expose the bootstrap admin key or administrative endpoints publicly without an appropriate security design.

## Later phases

- [ ] Customer phone/password and phone/OTP authentication
- [ ] JWT/session lifecycle and RBAC
- [ ] Cart and checkout
- [ ] Order creation and order lifecycle APIs
- [ ] Payment lifecycle and payment provider integration
- [ ] Coupons, tax, shipping, and refunds
- [ ] PostgreSQL integration and concurrency tests
- [ ] CI/CD and deployment hardening
