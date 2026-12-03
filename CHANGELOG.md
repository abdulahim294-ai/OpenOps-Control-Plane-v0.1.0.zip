# Changelog

## 0.3.0 — NabadGate integration-ready pilot foundation

- Rebranded the product as NabadGate to distinguish it from an unrelated established OpenOps FinOps platform; legacy Python module and environment prefix remain for compatibility.
- Added signed, operator-allowlisted HTTPS webhook dispatch with tenant allowlists, HMAC-SHA256, DNS public-IP checks, IP pinning, TLS hostname verification, no redirects, and bounded I/O.
- Moved external I/O outside PostgreSQL transactions and advisory locks.
- Added stale EXECUTING recovery and guarded retries.
- Added recursive redaction of common credential fields in API execution and audit responses.
- Added a streaming request-body limit, including chunked requests.
- Added tests for webhook signing, tenant restrictions, private-IP rejection, response redaction, execution recovery, OIDC console configuration, and wheel-packaged UI assets.
- Added a browser operations console using OIDC Authorization Code with PKCE; the access token remains in page memory and the PKCE verifier is tab-scoped.
- Added commercial pilot and buyer positioning materials; no customer purchase or contract is claimed.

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

- Initial local-first control plane.
- Deterministic policy and transparent risk assessment.
- Approval state machine, persisted idempotency, dry-run, safe action adapters, audit events, HTTP API, CLI, tests, CI, and release validation.
