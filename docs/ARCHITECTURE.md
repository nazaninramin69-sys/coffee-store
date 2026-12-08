# Architecture — V1

## Style
A Modular Monolith: one FastAPI deployment with separated API, service, repository, model, and schema layers. Microservices are intentionally out of scope.

## Request path
HTTP -> FastAPI endpoint -> Pydantic response schema -> CatalogService -> CatalogRepository -> SQLAlchemy Session -> PostgreSQL.

## Domain boundaries
- Product describes the coffee bean/product identity and origin.
- ProductVariant describes a purchasable configuration: package weight and grind type, with its own SKU and price.
- Inventory is maintained per warehouse and variant. Available stock is `on_hand - reserved`.
- InventoryMovement is an append-only audit ledger for physical stock changes. Reservation counters are maintained separately on Inventory.
- OrderItem will reference a ProductVariant and preserve a commercial snapshot.

## Money
Every stored monetary amount is integer Toman (`BIGINT`). Never use float or Decimal for persisted money. Coupon percentage discounts are basis points (`1500` means `15.00%`); fixed discounts and minimum order amounts are integer Toman. Conversion to a payment provider's unit happens only in its adapter.

## Transactions and inventory consistency
Application use cases own transaction boundaries. Repositories do not commit.
- Inventory writes lock the affected inventory row with `SELECT ... FOR UPDATE` on PostgreSQL.
- `available = on_hand - reserved` must never be negative.
- Reservation and release change only `reserved`.
- Fulfillment changes both `reserved` and `on_hand`, then writes a negative sale movement in the same transaction.
- Receipt, adjustment, return, and sale fulfillment write physical stock movements in the same transaction as the balance change.
- Reservation and movement reference codes are unique per inventory to prevent accidental duplicate operations.
- SQLite tests validate business rules but do not validate PostgreSQL row-lock behavior.

## Security boundary
V1 exposes public read-only catalog endpoints. Product writes and inventory adjustments are intentionally not exposed until authentication and authorization are implemented.

## Administrative API security (V1.1)
Public catalog reads remain unauthenticated. All `/api/v1/admin/*` operations require `X-Admin-API-Key`, configured via `ADMIN_API_KEY`. If the setting is absent, administrative endpoints are disabled with HTTP 503; missing or invalid keys return HTTP 401. This is a temporary local bootstrap control only, not production user authentication or RBAC. See ADR-009.

## Catalog write transactions (V1.1)
- Product creation and its initial variants/zero-stock MAIN warehouse inventory rows are committed as one unit of work.
- Product/variant updates use application services as transaction owners.
- Stock receipt increments a warehouse/variant inventory balance and appends an `InventoryMovement` record in the same database transaction.
- Products and variants are deactivated instead of hard-deleted to avoid breaking historical references.
- Stock receipts, reservations, reservation release/fulfillment, adjustments, returns, and movement history are implemented in V1.2.
- PostgreSQL concurrency behavior still requires integration testing with simultaneous requests before production.
