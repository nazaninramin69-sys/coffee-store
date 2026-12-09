# ADR-015 — Refunds, promotions, shipping and expiration

Status: accepted for the reference implementation (V1.7).

## Decisions
- Keep integer Toman and basis-point percentages. Admins configure capped coupons and per-customer limits. Coupon rows are locked before consumption, after inventory locks; pending and paid orders consume allowance, cancellations release it, refunds do not.
- Keep shipping as a local pricing policy with named, immutable codes, maximum package weight and optional free threshold. `STANDARD` falls back to existing environment defaults. Quotes are advisory, checkout recalculates, and new orders snapshot the method and coupon identity. Domestic only; no fabricated carrier tariff or network integration.
- Full simulated refunds are administrator-only and permitted before shipment. Lock the order, verify the successful mock payment and exact sale/reservation quantities, lock affected inventory rows in variant order, append compensating return movements, then persist the refund audit and payment/order statuses together. Unique order/payment references plus order locks prevent double returns. Do not mutate historical sales or fulfilled reservations. Partial refunds, physical returns, zero-total cancellation after fulfillment and external PSP reconciliation require separate designs.
- Expiry is an explicit CLI worker, not a task in every web-server process. Each sweep walks due orders by ID in bounded pages so a reconciliation-required order cannot starve later ones. Existing order locks protect races with payment and cancellation. External or ambiguous payment attempts are not auto-cancelled.

## Consequences
No new runtime dependencies or secrets are needed. Historical orders may lack snapshots. Full real refunds must use authenticated provider APIs and durable reconciliation rather than pretending a remote effect is part of a SQL transaction. Supervising the worker and choosing operational rates/refund policies remain deployment decisions.
