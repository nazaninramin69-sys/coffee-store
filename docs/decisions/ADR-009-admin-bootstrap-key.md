# ADR-009: Temporary Admin Bootstrap API Key

- Status: Accepted for local reference development only
- Date: 2026-12-08

## Context
The catalog needs administrative write operations before the full customer authentication and authorization milestone is implemented. Exposing product, category, or inventory write operations without protection would be unsafe.

## Decision
All `/api/v1/admin/*` routes require the `X-Admin-API-Key` header. The expected key is loaded from `ADMIN_API_KEY` through application settings and compared using a constant-time comparison. If no key is configured, the admin routes return `503 Service Unavailable` and remain disabled. A missing or incorrect key returns `401 Unauthorized`.

## Consequences
- Local development can exercise admin workflows without prematurely exposing unauthenticated write endpoints.
- The key must be long, random, stored only in local environment configuration or a secret manager, and never committed.
- This is not a user authentication system and does not provide per-user identity, roles, audit attribution, rotation policy, or fine-grained permissions.
- Before production deployment, replace this mechanism with the planned authentication/session and RBAC design.
