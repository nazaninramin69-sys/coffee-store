# V2.0 reference release checklist

## Scope

The reference implementation includes catalog and inventory, email/password and Iranian mobile auth, carts, quotes, checkout, inventory reservations, mock payments and refunds, order lifecycle and expiry worker, coupon/shipping configuration, admin reporting, deployment templates and CI. It is a backend reference for continued development, not a complete live e-commerce site.

## Evidence at package creation

- V1.9 source archive supplied by the owner; owner reported 129 successful tests on their machine.
- V2.0 non-PostgreSQL regression suite: 130 passed; 9 PostgreSQL cases collected/skipped (no server/driver in build environment).
- No new migration; ten historical migrations preserved byte-for-byte; schema head `a8d1e4b7c903`.
- New tests include phone registration/verification/recovery regressions, disabled-provider safeguards and an authenticated purchase-to-refund report. Two new PostgreSQL cases exercise concurrent refresh and reset versus refresh.
- Actual V2.0 PostgreSQL results, GitHub Actions, Docker build/start, image publishing and server deployment were not observed during package creation.

## Before merging the final PR

- [ ] Run `python scripts/apply_v2_0.py`; confirm exact schema revision, no pending schema changes and at least 139 passed, zero skipped/failures.
- [ ] Review the legacy identity counts and account-ownership limitation. Keep existing data intact.
- [ ] Verify `git status --short --branch`; stage reviewed source changes only. Never include `.env`, backup dumps, production credentials, archive ZIPs, or virtual environments.
- [ ] Commit to `feature/final-release`, push, create PR into `main` and verify both CI jobs (`test` and `image`) are green. CI uses fresh PostgreSQL 18 and all tests, plus non-root Docker image import and HTTP liveness smoke test. Do not merge a failing check.
- [ ] Merge; pull `main` locally with `git pull --ff-only origin main`; verify the working tree is clean.
- [ ] Tag the merged commit and publish the reference release only after checks pass:

```powershell
git tag -a v2.0.0 -m "Coffee Store V2.0 reference backend"
git push origin v2.0.0
```

Create a GitHub Release from that tag if desired; describe the scope and limitations below. Do not attach backups or secrets. The existing CI workflow can optionally publish a commit-SHA image to GHCR through manual workflow dispatch; it does not deploy to a server.

## Separate real-store go-live gates (not completed)

- Choose and implement authenticated Iranian PSP and SMS integrations, provider-side transaction and refund verification, reconciliation and sandbox acceptance tests.
- Verify email ownership before treating email as a trusted contact; review existing phone ownership and implement safe verified identity linking. Review session invalidation (access JWTs expire rather than being immediately revoked), account enumeration, abuse limits, and independent application security.
- Implement any required partial refunds, delivered-order returns, zero-total reversals, carrier integrations and applicable business/tax rules.
- Build the customer storefront and admin frontend or integrate a separate UI.
- Review and pin dependency/image versions; scan for vulnerabilities; set least-privilege DB roles, TLS and trusted proxies; monitor/alert on errors, resource use and workers; establish backup/restore drills and rollback plans.
- Run a real deployment to a chosen host with restricted staging, load testing and a separate production acceptance process. Do not collect customer payments while providers are disabled.
