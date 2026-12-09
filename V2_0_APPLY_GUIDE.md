# Coffee Store V2.0 — Final Reference Backend

This is the final planned reference-backend release, not a live shop or a claim of production certification. The schema revision stays `a8d1e4b7c903`; all ten historical migration files are unchanged.

## Local installation (Windows PowerShell)

1. Stop Uvicorn and background workers. Use the existing `feature/final-release` branch created from the merged V1.9 `main`. If it does not exist, create it from the synced main branch.
2. Extract the V2.0 ZIP directly into the existing `coffee_store` folder, allowing replacement of same-name source files. Keep `.env`, `.git`, `.venv` and database backups. No new secrets or schema changes are required.
3. Activate the existing virtual environment, then run:

```powershell
python scripts/apply_v2_0.py
```

The script installs the declared dependencies, runs `pip check`, checks the local PostgreSQL database and exact migration revision, runs `alembic check`, compiles the Python source, prints aggregate legacy identity counts, and runs all tests. The PostgreSQL cases create/drop isolated randomly named schemas; existing shop records are not test fixtures. The helper does not run a migration or alter existing shop tables. Keep the existing backups; take an additional backup if needed for your normal operational policy. The script fails if any test is skipped, fails, or fewer than 139 tests are reported.

Expected release gate: `139 passed` and `Release test gate: 139 passed, 0 skipped, 0 failed.` Package build confirmed **130 passed, 9 skipped** with SQLite (no PostgreSQL driver/server available). Seven existing PostgreSQL cases were reported passed by the owner for V1.9; two additional auth races await real PostgreSQL verification. CI and Docker must pass separately.

## Changed phone authentication contract

New registration accepts exactly one identity (email OR phone). Email ownership is not verified by the application. For a new phone account:

1. `POST /api/v1/auth/register`: full_name, phone and password.
2. `POST /api/v1/auth/phone/otp/request`: phone and `purpose=verify_phone`.
3. `POST /api/v1/auth/phone/otp/verify`: phone, code, **registration password**, and `purpose=verify_phone`.
4. Password or OTP login is now available for the verified phone. OTP login (`purpose=login`) does not require the password, but requires prior verification.

If a phone-only account was registered by someone else, the legitimate holder can request a password reset and choose a new password with the reset code; this verifies the phone and invalidates outstanding OTPs and refresh sessions. Already-issued access tokens continue until their short expiry. Earlier releases allowed OTP login to verify an unverified phone and allowed dual identity registration. V2.0 does not silently rewrite existing accounts: existing dual-identity accounts retain email/password login, but all phone login/recovery paths are disabled until ownership is reviewed and a safe account-linking/migration policy is designed. Review pre-V2 verified phone accounts before any public deployment. The apply script reports counts, not account identifiers. The initial phone-registration password confirmation is a breaking API change; update any earlier example requests accordingly.

## Publication

Do not create a release tag before the final test gate and GitHub Actions checks succeed. Follow [release checklist](docs/RELEASE_CHECKLIST.md). If a check fails, inspect the log instead of bypassing it. Version tag `v2.0.0` denotes the reference backend, not a deployed service.

## Live readiness

Real Iranian payment/PSP and SMS adapters are not included. Mock payments are simulations only. Production mode disables checkout and new phone registration/OTP requests while their respective adapters are disabled. Keep production-configured staging restricted to approved testers. Real payment reconciliation, provider callbacks/refunds, email ownership verification, legacy identity review, independent security review, dependency/image review, restore drill, capacity tests, production TLS/monitoring, and actual deployment remain separate gates. No customer-facing or admin graphical frontend is included.
