# Changelog

## 0.2.0 — production-hardening foundation

- Added OIDC JWT verification using a configured JWKS endpoint.
- Added default-deny role-based API authorization.
- Added tenant-scoped API reads, writes, and idempotency namespaces.
- Added PostgreSQL storage with JSONB, tenant/idempotency uniqueness, and transaction-level advisory locks.
- Added PostgreSQL per-execution SHA-256 audit hash chains and verification endpoint.
- Replaced the unauthenticated standard-library HTTP server with a FastAPI ASGI API.
- Added request validation, trusted-host and optional CORS controls, security headers, and ingress deployment guidance.
- Sanitized public action execution errors.
- Switched future-version licensing to PolyForm Noncommercial 1.0.0; documented the prior 0.1.0 Apache-2.0 distribution.

## 0.1.0

- Initial local-first OpenOps control plane.
- Deterministic policy and transparent risk assessment.
- Approval state machine, persisted idempotency, dry-run, safe action adapters, audit events, HTTP API, CLI, tests, CI, and release validation.
