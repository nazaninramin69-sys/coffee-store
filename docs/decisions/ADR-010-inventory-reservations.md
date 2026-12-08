# ADR-010: Inventory reservation lifecycle

## Status
Accepted for V1.2.

## Context
Physical stock and stock allocated to orders are different concepts. If reservations were represented as physical stock movements, the ledger would incorrectly imply that units entered or left the warehouse.

## Decision
- `inventories.on_hand` is the physical quantity.
- `inventories.reserved` is the quantity allocated to active reservations.
- `available = on_hand - reserved`.
- Active allocations are represented by `inventory_reservations`.
- Physical stock changes are represented by append-only `inventory_movements`.
- Reservation, release, fulfillment, adjustment, and return operations are transaction-owned service use cases.
- Write operations lock the affected inventory row with `SELECT ... FOR UPDATE`.
- Reservation references are unique per inventory. Movement references are also unique per inventory, when supplied.
- A reservation can transition only from `active` to `released` or `fulfilled`. Repeating a terminal transition returns HTTP 409.

## Consequences
- A reservation does not change `on_hand` and does not create a physical movement.
- Release reduces `reserved` only.
- Fulfillment reduces `reserved` and `on_hand`, then writes a negative `sale` movement in the same transaction.
- An adjustment cannot result in negative physical stock or reduce physical stock below reserved units.
- A return increases physical stock and writes a positive `return` movement.
- PostgreSQL concurrency behavior relies on row-level locks. SQLite tests validate domain behavior but do not validate PostgreSQL lock semantics.
