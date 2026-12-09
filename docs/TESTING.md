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


## V1.7 verification

Package build: `DATABASE_URL=sqlite:// python -m pytest -q` — **95 passed, 6 skipped**. Eleven new tests cover admin access, coupon normalization/validation/caps/limits, read-only quotes, domestic-only shipping, rate snapshots, refund replay, audit consistency, production mock rejection, zero-total and shipped-order rejection, and worker pagination beyond unresolved orders. Three additional opt-in PostgreSQL cases cover concurrent duplicate refunds, refund versus shipment, and concurrent coupon redemption across distinct stock rows. Together with V1.6's three PostgreSQL cases, the expected fully enabled total is **101 passed**.

Run `python scripts/apply_v1_7.py` on the target after preserving `.env`. It verifies migration and schema then executes all tests with temporary PostgreSQL schemas. Do not report the PostgreSQL tests as passed until that run succeeds. The test suite creates mock payments only; it is not a real provider or deployment test.

Offline SQL for the V1.6-to-V1.7 upgrade and its downgrade was generated successfully. Full-history offline SQL generation remains unsupported by an older data-dependent migration that reads live query results; run fresh installations against a real PostgreSQL database instead. Historical migration files were not edited.


## V1.8 verification

Package command `DATABASE_URL=sqlite:// python -m pytest -q`: **103 passed, 7 skipped**. Eight new tests cover administrator authorization, cost snapshot preservation, cost privacy, unknown costs, date boundaries and grouping, refund accounting, ranking and pagination, repeat buyers, coupon and stock filters, invalid ranges, and genuine CSV/XLSX exports with formula-safe cells. One new opt-in PostgreSQL test checks UTC grouping despite a different session timezone and exact numeric inventory totals above bigint range. On the target run `python scripts/apply_v1_8.py`; expected total **110 passed** with `COFFEE_PG_TEST=1`. PostgreSQL service/driver was not available in the package-build environment, so these seven cases remain unverified there. The offline upgrade SQL for V1.8 was generated successfully. No real payment settlement is tested.


## V1.9 deployment controls

`python scripts/apply_v1_9.py` verifies the V1.8 schema head (no new migration) and runs the entire suite with `COFFEE_PG_TEST=1` on local PostgreSQL. Expected: 129 passed. Build environment: 122 passed, 7 opt-in PostgreSQL skipped. New tests cover rejected unsafe production configurations, independent secrets, HS256-only tokens, pool settings, disabled docs, host/CORS allowlists, security headers, sensitive-validation redaction, generic errors/request logging, and database/schema readiness. GitHub Actions also exercises migrations from an empty PostgreSQL database and builds a non-root Docker image. CI, Docker and actual PostgreSQL were not available during package creation.


## V2.0 final release verification

Run `python scripts/apply_v2_0.py` on the local PostgreSQL machine. The helper checks the existing schema, prints aggregate legacy identity counts and runs `scripts/verify_tests.py`. The release test gate requires at least 139 tests with zero skips and failures. Package build with SQLite: 130 passed, 9 opt-in PostgreSQL tests skipped. New regression tests cover first phone verification requiring password, single identity registration, unverified OTP login prevention, recovery invalidating pending OTPs, legacy dual identity handling, disabled-provider safeguards and an authenticated purchase/refund/report flow. Two new opt-in PostgreSQL races verify concurrent refresh rotation and password reset versus refresh. GitHub Actions uses the same no-skips gate on disposable PostgreSQL and checks a running non-root container's HTTP liveness. Neither PostgreSQL nor Docker/CI was available for V2.0 package execution. No new migration. See [release checklist](RELEASE_CHECKLIST.md) for current acceptance status; older sections describe historical releases.
