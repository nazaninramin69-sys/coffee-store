# ADR-012: Phone Authentication, OTP, and Rate Limiting

## Decision

Add Iranian mobile numbers as an alternative user identity while preserving existing email accounts. Normalize phone numbers to E.164-like `+989xxxxxxxxx` form. Phone/password login requires a verified phone. Support phone verification, passwordless phone login, and phone-based password reset with one-time codes.

Persist OTP records and atomic rate-limit buckets in PostgreSQL. Persist only HMAC-SHA256 OTP hashes using `OTP_SECRET_KEY`, or the configured JWT secret as a fallback. OTPs expire, have a bounded number of attempts, are single-use, and cannot be resent during the cooldown. Password reset revokes all active refresh-token sessions.

Use a development-only console SMS adapter behind a `SmsSender` interface. A production provider must be selected and implemented before deployment.

## Rationale

The existing email/password flow must remain backward compatible. A nullable email field permits phone-only accounts without introducing a second user table. Database-backed OTP and rate-limit records behave consistently across multiple application workers, unlike process-local counters.

## Consequences

- Existing email users and their password hashes remain unchanged.
- The users table gains normalized phone and phone-verification fields.
- A phone-only account cannot be downgraded to the V1.3 schema until an email is assigned.
- OTP delivery in development is visible in application logs; production must not use the console adapter.
- Rate-limit buckets use fixed windows and can be periodically cleaned after their retention period.
- The application must be configured with strong `JWT_SECRET_KEY` and `OTP_SECRET_KEY` values.
- Rate limiting uses the direct ASGI client address. Deployments behind a reverse proxy must configure trusted proxy handling deliberately; arbitrary forwarded headers must not be trusted.
