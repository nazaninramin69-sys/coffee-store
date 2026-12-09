# ADR-013: Shopping Cart and Transactional Checkout

- Status: Accepted
- Release: V1.5

## Context

The catalog exposes purchasable product variants, inventory is tracked by warehouse, and the order schema stores commercial snapshots. Checkout must not trust prices or stock quantities supplied by a client.

## Decisions

- Each customer has at most one persistent cart; a cart contains at most one row per product variant.
- Cart operations require an authenticated active user. Customers can only access their own cart, address, and orders.
- Cart rows store a variant and quantity only. Prices and product descriptions are read from the current catalog and are snapshotted when an order is created.
- Checkout uses an address owned by the customer and reserves stock from the active warehouse configured by `CHECKOUT_WAREHOUSE_CODE`.
- Checkout locks affected inventory rows with `SELECT ... FOR UPDATE`, validates current variant state and available stock, creates the order and item snapshots, increments reserved stock, creates active inventory reservation rows, increments coupon usage when applicable, and clears the cart in one database transaction.
- Coupon percentages use basis points, matching the existing `Coupon` model. Fixed coupons use integer Toman. The discount is capped at the merchandise subtotal.
- Shipping is calculated in integer Toman as a base fee plus a fee for each started kilogram. Free shipping is based on the merchandise subtotal before coupon discount.
- Newly created orders are `pending`. Cancellation is permitted only while pending, releases all active inventory reservations, and restores the coupon usage count. Payment capture, order fulfillment, shipping-provider calls, and admin order management are separate later workflows.

## Consequences

- Cart contents do not reserve stock; stock is checked when items are added/updated and revalidated under row locks at checkout.
- A checkout that fails validation rolls back order creation, coupon usage, reservations, and cart clearing.
- SQLite tests validate domain/API behavior but cannot prove PostgreSQL row-lock concurrency semantics.
- Shipping settings and checkout warehouse must be configured for the operating business before launch.
