# ADR-007: Warehouse inventory

## Status
Accepted.

## Decision
- Stock is tracked by `ProductVariant` and `Warehouse`.
- `on_hand` is physical stock.
- `reserved` is the part of physical stock allocated to active orders.
- `available = on_hand - reserved`.
- Physical changes are represented by `InventoryMovement`.
- Allocation lifecycle is represented separately by `InventoryReservation`.
- Inventory operations are transaction-owned service methods and lock affected inventory rows on PostgreSQL.

See ADR-010 for reservation lifecycle and state transitions.
