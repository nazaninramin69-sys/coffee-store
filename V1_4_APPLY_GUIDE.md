# Applying the V1.4 package to the existing Windows project

This archive contains the V1.4 source tree. It does not contain `.env`, `.venv`, `.git`, or database backups.

## 1. Keep the existing environment

Do not delete or replace:
- `.env` — it contains your real database URL and secrets.
- `.venv` — your existing Python virtual environment.
- `.git` — your local Git history.

Extract the archive into the existing `coffee_store` project folder and allow source files to be overwritten. The archive intentionally does not include `.env`, `.venv`, or `.git`.

## 2. Configure secrets

Keep your current `DATABASE_URL` and `JWT_SECRET_KEY` in `.env`. Add a separate random `OTP_SECRET_KEY` (at least 32 characters). Generate secrets locally in PowerShell:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Run it twice to get independent JWT and OTP secrets. Never send these values in chat or commit `.env`.

For local development only:

```dotenv
APP_ENV=development
SMS_PROVIDER=console
AUTH_RATE_LIMIT_ENABLED=true
OTP_TTL_SECONDS=300
OTP_MAX_ATTEMPTS=5
OTP_RESEND_COOLDOWN_SECONDS=60
```

The console SMS adapter writes OTP messages to the local application log. It is not a production SMS integration.

## 3. Confirm the database revision

Before migration, create a fresh PostgreSQL backup and run:

```powershell
alembic current
alembic heads
```

The expected current database revision is `b7c2d9e41a60`; the new head is `c4f8a91d2e70`.

If the current revision is not `b7c2d9e41a60`, stop and investigate before applying this migration.

## 4. Install, migrate, and test

```powershell
python -m pip install -r requirements.txt
alembic upgrade head
alembic current
alembic check
pytest -q
```

Expected current revision:

```text
c4f8a91d2e70 (head)
```

The package was verified here with 62 passing tests on isolated SQLite and PostgreSQL offline migration SQL generation. You must still execute the migration and `alembic check` against your actual PostgreSQL instance.

## 5. Test phone OTP locally

Start the API:

```powershell
uvicorn app.main:app --reload
```

Register a phone-first account in Swagger at `/docs`:

```json
{
  "full_name": "Coffee Customer",
  "phone": "09123456789",
  "password": "a-long-password-at-least-12"
}
```

Request verification:

```json
{
  "phone": "09123456789",
  "purpose": "verify_phone"
}
```

Find the development OTP in the application terminal log, then verify:

```json
{
  "phone": "09123456789",
  "code": "123456",
  "purpose": "verify_phone"
}
```

The code above is only an example; use the actual six-digit code from your local log.

Phone/password login is allowed after verification. Passwordless OTP login uses `purpose: "login"` in both request and verification calls.

## 6. Git workflow

After local PostgreSQL migration, schema check, and tests pass:

```powershell
git status --short --branch
git switch -c feature/phone-authentication
git add -A
git diff --cached --check
git diff --cached --stat
git commit -m "feat(auth): add phone OTP authentication and rate limiting"
git push -u origin feature/phone-authentication
```

Review the staged files before committing. Never stage `.env`, backups, or `.venv`.

Create the pull request from `feature/phone-authentication` into `main`. Do not merge until the PostgreSQL checks are successful.

## Remaining production work

- Select and implement a real SMS provider behind `SmsSender`.
- Configure trusted proxy IP handling if deployed behind a reverse proxy.
- Perform an independent security review.
- Configure production secrets and deployment settings.
