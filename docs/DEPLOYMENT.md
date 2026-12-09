# V2.0 deployment guide — controlled staging baseline

This repository is a reference backend. A production-configured staging instance is possible, but it is not a live store: real payment and SMS adapters, merchant/provider credentials, reconciliation, independent security review and operations sign-off are still required. No frontend or live deployment target is provided.

## Environments

- Local Windows: keep `APP_ENV=development`, `DEBUG=true`, your existing PostgreSQL URL and secrets. Console SMS logs OTPs; mock payments simulate funds only. Never expose this environment to the internet or share its logs.
- CI: GitHub Actions creates a disposable PostgreSQL 18 database, runs the entire migration chain and `alembic check`, runs SQLite and PostgreSQL tests, builds the non-root image and tests import/UID and live HTTP liveness. The credentials in the workflow are disposable test data. CI has read-only repository permissions except for the explicit manual publish job.
- Production-configured staging: `APP_ENV=production`, `DEBUG=false`, unique random JWT and OTP keys, rate limiting on, explicit `ALLOWED_HOSTS` and optional HTTPS `CORS_ORIGINS` JSON arrays. Only `SMS_PROVIDER=disabled` and `PAYMENT_PROVIDER=disabled` are accepted until real adapters exist. Secrets are injected at runtime, never baked into the image.

## Container staging (Linux host; Docker Compose v2 required)

1. Provision an external PostgreSQL instance; restrict network access to the application host. Create a dedicated login, never use the default `postgres` superuser. Use a migration owner/role with schema DDL permissions; preferably give API/worker a separate least-privilege DML role, including sequence usage. Configure role grants for present and future tables. In the example, one dedicated account is used for simplicity; if splitting roles, override `DATABASE_URL` for the one-shot migrate job through a separate protected env file or runtime secret injection. Verify `sslmode=verify-full`, server hostname and CA trust. For a private CA, mount its certificate read-only and set `sslrootcert` in the URL. Do not put database credentials in source control or commands saved in shell history.
2. Copy `deploy/production.env.example` to `deploy/production.env` on the host; limit file permissions (`chmod 600 deploy/production.env`). Replace all placeholder credentials and hostnames. Generate each secret independently with a cryptographically secure generator (`python -c 'import secrets; print(secrets.token_urlsafe(48))'`). Store secrets in a managed secret store where available. Hostnames must include the real public host and `127.0.0.1` for the internal readiness check. Configure the reverse proxy's actual trusted IP (as seen inside the container) using `FORWARDED_ALLOW_IPS`; never use `*`. The host proxy example overwrites forwarding headers rather than trusting client-supplied values.
3. Before upgrading an existing deployment, stop writes and worker, take a database backup using `pg_dump` and test a restore to a separate database. Verify restore and rollback plan. Build and apply migrations explicitly once; do not run migrations at every API startup:

```sh
docker compose -f compose.production.yml build
docker compose -f compose.production.yml --profile maintenance run --rm migrate
docker compose -f compose.production.yml up -d api worker
docker compose -f compose.production.yml ps
curl -f http://127.0.0.1:8000/health/live
curl -f http://127.0.0.1:8000/health/ready
```

The API and worker run as a non-root user with read-only root filesystem, a temporary `/tmp`, dropped capabilities and bounded container logs. The API binds only the host loopback address. The worker is an independent process, default sweep interval 60 seconds. Docker's restart policy restarts crashed processes; an unhealthy check does not itself guarantee a restart or trigger alerting.

4. Terminate TLS at a trusted host reverse proxy. `deploy/nginx.conf.example` is a template for an HTTPS listener, HTTP redirect and request-size limit. Obtain real certificates, substitute host/certificate paths, review `nginx -t`, configure firewall and ensure the backend port is not publicly reachable. Set upstream timeouts, DDoS/edge limits and health/alert checks appropriate for your traffic. V2.0 automatically blocks checkout/payment initiation and new phone signup/OTP requests with disabled providers. Restrict the site to approved staging users until real adapters and all go-live gates are complete. Do not accept real orders with disabled payments.
5. In CI, a clean database is migrated to head, and the same migration revision is checked by production readiness. No new V1.9 or V2.0 migration. When adding a future migration, update `EXPECTED_SCHEMA_REVISION` in `app/health/router.py` and the rollout script together.

## Monitoring and security controls

- `GET /health/live` verifies process responsiveness; `GET /health/ready` checks DB connection and (production) exact Alembic revision. Returns 503 on failure, without credentials or raw SQL errors. Probe externally, alert on failures, monitor database saturation/replication and expiry-worker sweep logs. No hosted metrics collector or alerting account is included.
- HTTP logs include generated request ID, method, route template, response status and duration until response headers; unhandled request errors expose only a generic 500 response and log exception class, not exception message. The application does not intentionally log bodies, Authorization headers, raw URLs or query strings. Container Uvicorn access logs are disabled. Configure reverse-proxy and third-party logs separately; redact sensitive data and restrict log access. JSON application logging is enabled in production. Streaming errors after headers are outside the middleware's generic response guarantee.
- Pydantic 422 responses keep `loc`, `type`, and a generic message, but no raw input or validation context. This changes detailed validation messages by design to avoid echoing passwords/OTP. API responses use no-store, nosniff, deny framing, and no-referrer; HSTS is sent when HTTPS is recognized. Production disables Swagger, ReDoc and OpenAPI. Explicit CORS and Host allowlists are configured at startup. CORS is not authentication.
- Connection limits per process default to pool size 5 and overflow 5; budget max connections across API workers, expiry worker and maintenance processes. Recycle after 1800 seconds, pre-ping, hide SQL parameters, connect timeout 5s, pool wait 10s. Tune using actual load tests, not guesses. Request/database query execution deadlines and per-tenant resource quotas require additional design.
- Periodically run `docker compose -f compose.production.yml --profile maintenance run --rm migrate python -m app.cli cleanup-auth-data` (maintenance command replaces the migration service command). JWT logout/reset behavior still revokes refresh sessions, not already issued access JWTs before expiry.
- Back up encrypted, access-controlled data to separate storage. Validate restore regularly; archive-list checks alone are not restore tests. Define retention, RPO/RTO, credential rotation and incident response. Review dependency vulnerabilities and pin reviewed image/dependency digests for a real deployment; the template currently uses version ranges and major-tag official GitHub Actions.

## CI and release

On every PR and push to main, GitHub Actions runs database/test and image jobs. Configure branch protection to require both checks before merging. For an optional release image, run `Coffee Store CI` manually on main with `publish_image=true`; the publish job runs only after both checks succeed, and pushes a commit-SHA tag to GHCR. Verify package permissions and record the actual image digest; tags are not intrinsically immutable. This is continuous delivery of an image, not automated deployment to any server. No cloud account, DNS, registry push or deployment has been executed by the package author.

## Development Compose compatibility

The existing `docker-compose.yml` remains local-only and exposes database/API on loopback. PostgreSQL 18 uses a volume at `/var/lib/postgresql`; V1.9 uses a new named volume for this layout. If you have an older Docker data volume, do not delete it or assume it migrates automatically: restore a verified backup into the new volume. The user's existing Windows PostgreSQL is unaffected; Docker is optional for local verification and may conflict with an already-running local port 5432.
