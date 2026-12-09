# ADR-018 — Final reference release: identity activation and verification gates

Status: accepted for V2.0 reference scope; not an external security approval.

## Context

Previous versions allowed dual email/phone registration without proving ownership of both. A password set by an untrusted registrant could also become usable if a different holder activated the unverified phone using passwordless OTP login. A password reset and concurrent refresh could interleave, leaving a newly rotated refresh session outside the reset revocation set. Deployment templates disabled real payment/SMS but previously permitted order reservation and phone signup even without a usable provider.

## Decisions

- Require exactly one identity for new registration. Initial phone verification requires the registration password plus OTP. OTP login is only for previously verified phone-only accounts. A phone-only account holder can use password-reset OTP to set a new password and verify the phone; invalidate other outstanding OTPs and refresh sessions. Do not grant phone recovery or phone login to legacy dual-identity records without a separate verified ownership process. Preserve their email login and database records. Email ownership is still not verified.
- Lock the user row before refresh-token rows during rotation and before password authentication and OTP/reset flows, and re-read after locking; password reset and issuance are serialized per user on PostgreSQL. Logout locks the submitted refresh row. Access JWTs remain valid until expiry; session-family compromise/reuse detection remains future work.
- Fail closed for new checkout/payment initiation and new phone registration/OTP requests in production with disabled providers. No external PSP/SMS calls or real money transfer are implemented.
- No migration is needed. A guarded local verification script checks the schema, all tests and aggregate legacy identity counts. CI refuses skipped/missing tests and runs a Docker HTTP liveness smoke test. Provider acceptance, independent review and deployment are separate gates.

## Consequences

Phone verification payload changes (password required with verify_phone); first-time passwordless login requires prior verification or password reset. Old dual identities retain email-only login and require manual review before linking. Existing verified phones need ownership review; the release cannot retroactively prove ownership. All earlier migration files remain unchanged. Two new opt-in PostgreSQL auth race tests require a real PostgreSQL run.
