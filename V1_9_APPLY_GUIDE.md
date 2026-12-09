# V1.9 — local verification and Git publication

This version adds deployment configuration and HTTP/production controls, not a schema migration. Expected Alembic head stays `a8d1e4b7c903`.

1. Stop the local Uvicorn process. On the existing V1.8 `main`, run `git switch -c feature/production-readiness` (if the branch already exists, switch to it instead).
2. Extract this archive into the existing repository. Keep `.env`, `.git`, `.venv`, and your backups. The archive has no private credentials.
3. Keep the existing local `.env` in development mode (`APP_ENV=development`, not production). No new required local secrets or Docker install.
4. From the project root and activated virtual environment:

```powershell
python scripts/apply_v1_9.py
```

Expected: `a8d1e4b7c903 (head)`, `No new upgrade operations detected.`, and **129 passed** (122 non-PG tests plus 7 PostgreSQL opt-in tests). This is an expected full target result, not a claim that the PostgreSQL tests were run during package creation. The helper installs requirements, checks the local database identity/revision and schema, compiles source, then runs tests; it never upgrades/downgrades or restores the live database. PostgreSQL cases create/drop isolated QA schemas; keep regular backups. A new backup is not required for an application-only rollout.

If all checks pass, inspect `git status --short --branch`, then stage the changes (`git add -A`), run `git diff --cached --check` and inspect `git diff --cached --name-only` to exclude `.env`, `deploy/production.env`, backups and other private data. Commit and push `feature/production-readiness`. In the PR, wait for the `Coffee Store CI` test and image jobs to succeed before merging. The workflow does not deploy to a server. Manual image publication is opt-in on main only.

See [deployment guide](docs/DEPLOYMENT.md) for staging infrastructure. Do not switch the local Windows project to production mode just to run its tests. Real payments, SMS and production go-live are not implemented in this release.
