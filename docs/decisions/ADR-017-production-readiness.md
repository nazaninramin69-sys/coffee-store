# ADR-017 — fail-closed deployment baseline

Status: accepted for V1.9 reference backend.

- Production-configured processes reject debug mode, missing/placeholder/equal JWT and OTP keys, disabled rate limiting, unapproved hosts/origins, default/weak database credentials and enabled mock payment or console SMS. Secrets are not included in validation diagnostics. Strong randomness and actual database grants still require operator verification.
- Use explicit host/HTTPS origin configuration, short-lived JWT, conservative HTTP headers, redacted request validation, request IDs and structured application logging. No raw request data is intentionally logged by the HTTP middleware.
- Keep database migration as an explicit, one-shot operation. No schema change for V1.9; readiness checks V1.8 head.
- Ship a non-root runtime-only container, independent expiry worker, local-only binding, external PostgreSQL configuration and reverse proxy example. A controlled staging environment is the target, not a live payment-enabled store.
- PR CI tests a fresh PostgreSQL 18 migration and full suite, then validates the image. Optional manually triggered main-branch publishing is gated on CI; deployment remains an operator decision. No provider credentials or real deployment were supplied.
