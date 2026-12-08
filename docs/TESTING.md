# Testing

## Automated test suite

Run the test suite from the repository root with the project virtual environment active:

```powershell
pytest -q
```

The latest local verification reported:

- **36 passed**
- Test database: isolated in-memory SQLite
- One non-blocking Starlette/httpx deprecation warning from the test client dependency

List the collected tests with:

```powershell
pytest --collect-only -q
```

## Test coverage

The current suite includes:

- Public catalog and category read endpoints
- Administrative catalog write endpoints and admin-key enforcement
- Product variant and inventory domain constraints
- Inventory receipts, balances, reservations, release, fulfillment, adjustments, returns, and movement history
- Reservation and movement reference uniqueness
- Health and readiness endpoints
- ORM mapper configuration and model relationships

## Database migration checks

Check the current revision:

```powershell
alembic current
```

Check whether ORM metadata differs from the applied database schema:

```powershell
alembic check
```

The latest local PostgreSQL check reported:

```text
No new upgrade operations detected.
```

## Important limitations

- The automated suite uses SQLite in-memory databases; it does not run against the developer's PostgreSQL database.
- SQLite does not implement PostgreSQL row-level `SELECT ... FOR UPDATE` locking semantics.
- PostgreSQL concurrency behavior for parallel reservation and fulfillment requests remains to be verified.
- Passing the current automated suite and migration check does not by itself establish production readiness.
