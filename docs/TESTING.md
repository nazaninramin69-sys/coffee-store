# Testing

## Automated suite

Run from the repository root with the virtual environment active:

```powershell
pytest -q
```

Latest package-build verification: **47 passed** using an isolated in-memory SQLite database. This result was produced in the build environment; rerun the suite on the target Windows/PostgreSQL development machine after replacing the files.

The suite covers catalog APIs, admin JWT authorization, inventory operations, domain constraints, model relationships, health endpoints, registration, login, password hashing, access-token authentication, refresh-token rotation, logout revocation, and customer/admin authorization boundaries.

## Migrations

```powershell
alembic current
alembic heads
alembic check
```

V1.3 adds migration `b7c2d9e41a60` after `a81d6e4c9f20`. Back up PostgreSQL before applying it:

```powershell
alembic upgrade head
alembic current
alembic check
```

## Database-specific limitations

- The automated suite uses SQLite in-memory databases, not PostgreSQL.
- SQLite does not implement PostgreSQL row-level `SELECT ... FOR UPDATE` locking semantics.
- PostgreSQL migration compatibility and refresh-token rotation under concurrent requests must be verified on PostgreSQL.
- A passing SQLite suite and migration check do not by themselves establish production readiness.
