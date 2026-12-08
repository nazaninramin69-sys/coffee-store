# ADR-008: Integer Toman Storage

- Status: Accepted
- Every persisted monetary amount is a signed 64-bit integer Toman (`BIGINT`).
- No floating-point money calculations.
- Coupon percentages use basis points (`10000 = 100%`); fixed discounts are Toman.
- Legacy commerce tables are required to be empty for the initial conversion migration because the previous Numeric currency unit was not documented. The migration stops rather than guessing.
