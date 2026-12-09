# Testing

## Automated suite

Run from the repository root with the virtual environment active:

```powershell
pytest -q
```

Package-build verification for V1.5: **73 passed** using isolated in-memory SQLite. The suite covers catalog, admin authorization, inventory operations, domain constraints, model relationships, health endpoints, email authentication, phone normalization and registration, OTP verification and login, password reset, refresh-session revocation, rate-limit bucket behavior, shopping cart operations, checkout totals, coupon validation, inventory reservations, and order cancellation.

## Migration checks

Current migration chain:

- `a81d6e4c9f20` — inventory reservations
- `b7c2d9e41a60` — refresh-token sessions
- `c4f8a91d2e70` — phone authentication, OTP, and rate-limit buckets
- `d5a7c9e2f410` — shopping carts and cart items

Before applying V1.5 to PostgreSQL, create a fresh backup and confirm the current revision is `c4f8a91d2e70`.

```powershell
alembic current
alembic heads
alembic upgrade head
alembic current
alembic check
```

The V1.4 migration was applied to the project owner’s PostgreSQL database. The V1.5 migration SQL was generated for the new revision only. The V1.5 migration must still be applied to the target PostgreSQL instance and followed by `alembic check`.

## PostgreSQL integration checks still required

- Apply migration `d5a7c9e2f410` against the actual PostgreSQL database.
- Verify `alembic check` reports no pending model changes.
- Exercise cart, checkout, coupon, and cancellation APIs against PostgreSQL.
- Verify concurrent checkout requests cannot over-reserve stock.
- Exercise phone registration, OTP, password reset, and rate limits against PostgreSQL.
- Verify concurrent OTP issuance and rate-limit bucket updates under parallel requests.
- Verify inventory reservation/fulfillment concurrency (existing V1.2 follow-up).

## Security and deployment limitations

- The console SMS adapter is development-only; select and implement a production SMS provider.
- Rate limiting uses the ASGI client's direct IP. Behind a reverse proxy, configure trusted proxy handling explicitly; do not trust arbitrary forwarded headers.
- Rate-limit buckets and old OTP rows should be cleaned periodically with `python -m app.cli cleanup-auth-data`.
- Email verification, external SMS gateway integration, deployment hardening, and independent security review remain future work.
- Access JWTs remain valid until their short expiry; password reset revokes refresh sessions but does not immediately revoke already-issued access JWTs.

## V1.6 verification

`python -m pytest -q`: 84 passed, 3 PostgreSQL tests skipped in the package build (SQLite, DATABASE_URL=sqlite://). On the target PostgreSQL host, set `COFFEE_PG_TEST=1` and rerun pytest to exercise real row locks in fresh temporary schemas. Tests cover duplicate initiation/callback, competing checkout, and payment-versus-cancellation races. They do not prove live PSP behavior. See V1_6_APPLY_GUIDE.md.
