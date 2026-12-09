# ADR-011: Authentication and Authorization

## Decision

Use email/password authentication for the current release. Hash passwords with Argon2. Issue short-lived signed JWT access tokens and opaque random refresh tokens. Persist only SHA-256 hashes of refresh tokens and rotate a refresh token whenever it is used. Admin endpoints require an active authenticated user whose persisted `is_admin` flag is true.

The initial administrator is created through an interactive local CLI command rather than a public bootstrap endpoint.

## Rationale

The existing `users` table already requires email and a password hash, and already contains an `is_admin` flag. This approach preserves existing user data and avoids introducing a second identity model during this increment.

## Consequences

- A JWT signing secret must be configured outside source control.
- Refresh-token hashes and expiry/revocation metadata require a new table.
- Existing admin API-key clients must migrate to Bearer JWTs.
- Phone OTP, SMS integration, email verification, password reset, and rate limiting are not included in this increment.
