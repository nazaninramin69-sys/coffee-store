# Coffee Store V1.8 — Apply guide

## One-command local rollout

1. Stop the local application and any workers. On the existing `feature/admin-reporting` branch, extract the package directly into the repository, overwriting matching tracked files. Preserve `.env`, `.git`, `.venv` and external database backups.
2. With the virtual environment active and PostgreSQL running, execute:

```powershell
python scripts/apply_v1_8.py
```

The script installs dependencies (new `openpyxl`), checks that the head is `a8d1e4b7c903` and current revision is `f7c9e1a4b632` or the new head, creates and list-checks an external PostgreSQL dump, migrates, checks models and schema, and runs all tests with temporary PostgreSQL schemas enabled. Archive list checking is not a full restore test. No new environment variables are needed. Do not publish if any step fails. Expected: `a8d1e4b7c903 (head)`, `No new upgrade operations detected.`, `110 passed`.

## Verification

Build environment: 103 SQLite tests passed and 7 PostgreSQL tests collected but skipped. PostgreSQL upgrade and downgrade SQL generated offline for the new revision. Actual migration and PostgreSQL checks remain for the target computer. The nine preceding migration files were preserved exactly. Downgrading this revision drops cost data and the two reporting indexes; back up first and do not downgrade casually.

## Admin API examples

Authenticate an active administrator via `/api/v1/auth/login`; send the resulting Bearer access token in the Authorization header. All reporting paths use `GET /api/v1/admin/reports/{report}`:

| Report | Example query |
|---|---|
| dashboard | `?start_date=2026-01-01&end_date=2026-12-31` |
| sales | `?group_by=month&start_date=2026-01-01&end_date=2026-12-31` |
| products | `?sort=worst&limit=20&offset=0` |
| customers | `?limit=100` |
| inventory | `?low_stock=5&limit=100` |
| coupons | `?format=csv` |
| refunds | `?format=xlsx` |

Use `format=json` (default), `csv`, or `xlsx` for all reports. Date filters are inclusive Gregorian UTC dates; inventory is always current. Sales are cohorts by order creation with current order status, not cash receipts. Export includes only the selected page, where applicable. Refund events are reported separately by refund date. The dashboard API is not a visual admin website.

### Set cost for new sales

`PATCH /api/v1/admin/variants/{variant_id}` with an administrator token and JSON `{"unit_cost_toman": 200000}`. This is an example, not a real coffee cost. Set actual per-pack unit costs for each variant. Null clears the catalog cost for future checkouts only. Costs are copied at order creation and not exposed to customers. Older orders remain unknown, including those with a cost added later to the catalog. Estimated merchandise margin excludes shipping expense, fees, tax and overhead. Current inventory cost is not lot-level accounting valuation. Reports include simulated sales and refunds; do not treat them as real bank settlements.

### Publish after all checks pass

Inspect `git status --short --branch`, stage only intended files, verify `.env`, backup dumps and archives are excluded, then commit and push the feature branch. Merge a pull request to main. Production gateway, SMS, partial/physical returns, deployment and security review remain pending.
