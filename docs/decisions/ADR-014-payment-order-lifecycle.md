# ADR-014 — Payment and order lifecycle

## Decision

Persist payment authority, order payment deadline, and a partial unique index allowing only one pending/successful attempt per order. Use an order row lock before modifying payment or stock. Successful simulated verification consumes active reservations and records stock movements in the same commit. Check reservation totals against immutable order items before any stock change. Pending order cancellation/expiry releases stock, closes only local mock attempts, and restores coupon use; block unknown payment attempts for reconciliation. Admin stock endpoints cannot directly release/fulfill order-owned reservations. Zero-total orders do not create a positive-amount payment row.

Customer order transitions: pending -> paid or cancelled. Admin fulfillment: paid -> processing -> shipped -> delivered. No refund workflow is implemented. A persisted deadline defaults to 30 minutes for new checkout; migration assigns 30 minutes from creation for existing pending orders.

Mock gateway is disabled by default, gated to development/test and separately keyed HMAC verification. Its signature is a simulation only; production adapters need a new authenticated server-to-server verification and reconciliation flow. No real PSP was selected. Amounts remain integer Toman internally. Never promote mock-paid orders into production.

The V1.5 API needed an owned address but provided no address creation endpoint; V1.6 adds authenticated customer address CRUD with Iranian phone/postal-code validation and user-row serialization of default-address changes.

## Verification

84 isolated SQLite tests passed, including new payment and address tests. Three optional PostgreSQL concurrency tests (duplicate start/callback, cancel/payment race, competing checkout) require the target PostgreSQL environment. Offline migration SQL generated; live upgrade and schema check pending.
