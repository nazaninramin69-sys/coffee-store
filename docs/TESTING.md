# Testing

## Automated suite

Run from the repository root with the virtual environment active:

```powershell
pytest -q
```

Package-build verification: **62 passed** using isolated in-memory SQLite. The suite covers catalog, admin authorization, inventory operations, domain constraints, model relationships, health endpoints, email authentication, phone normalization and registration, OTP verification and login, password reset, refresh-session revocation, and rate-limit bucket behavior.

## Migration checks

Current migration chain:

- `a81d6e4c9f20` — inventory reservations
- `b7c2d9e41a60` — refresh-token sessions
- `c4f8a91d2e70` — phone authentication, OTP, and rate-limit buckets

Before applying V1.4 to PostgreSQL, create a fresh backup and confirm the current revision is `b7c2d9e41a60`.

```powershell
alembic current
alembic heads
alembic upgrade head
alembic current
alembic check
```

The V1.4 migration SQL was generated in PostgreSQL offline mode as a syntax/DDL review. The target PostgreSQL instance must still execute the migration and `alembic check`.

## PostgreSQL integration checks still required

- Apply migration `c4f8a91d2e70` against the actual PostgreSQL database.
- Verify `alembic check` reports no pending model changes.
- Exercise phone registration, OTP, password reset, and rate limits against PostgreSQL.
- Verify concurrent OTP issuance and rate-limit bucket updates under parallel requests.
- Verify inventory reservation/fulfillment concurrency (existing V1.2 follow-up).

## Security and deployment limitations

- The console SMS adapter is development-only; select and implement a production SMS provider.
- Rate limiting uses the ASGI client's direct IP. Behind a reverse proxy, configure trusted proxy handling explicitly; do not trust arbitrary forwarded headers.
- Rate-limit buckets and old OTP rows should be cleaned periodically with `python -m app.cli cleanup-auth-data`.
- Email verification, external SMS gateway integration, deployment hardening, and independent security review remain future work.
- Access JWTs remain valid until their short expiry; password reset revokes refresh sessions but does not immediately revoke already-issued access JWTs.
