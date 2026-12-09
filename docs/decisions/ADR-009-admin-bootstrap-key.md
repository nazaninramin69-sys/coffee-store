# ADR-009: Temporary Admin Bootstrap API Key (Superseded)

## Status

Superseded by [ADR-011: Authentication and Authorization](ADR-011-authentication-and-authorization.md) in V1.3.

## Historical decision

V1.1 initially protected `/api/v1/admin/*` routes with a shared `X-Admin-API-Key` loaded from `ADMIN_API_KEY` and compared using a constant-time comparison. This was an interim local-development safeguard, not user authentication or role-based authorization.

## Current behavior

The shared API key is no longer used. Administrative endpoints require a valid Bearer JWT for an active database user whose `is_admin` flag is true. See ADR-011.
