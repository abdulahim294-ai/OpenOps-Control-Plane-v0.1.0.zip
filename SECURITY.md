# Security policy

NabadGate 0.3.0 adds production-oriented security controls, but it is not a security certification and must be configured and independently reviewed before use with privileged systems.

## Reporting

Report suspected vulnerabilities privately to **abdulahim294@gmail.com**. Include the affected version, deployment mode, reproduction steps, impact, and any safe proof-of-concept. Do not include production secrets, personal data, or customer payloads.

## Security controls

- OIDC JWT verification against a configured JWKS endpoint; issuer, audience, expiry, issue time, and subject are required.
- Fixed signing algorithm allowlist (RS256, ES256); algorithm selection is not taken from untrusted configuration.
- Default-deny role checks for read, execute, and approve operations; request owners cannot approve their own executions.
- Tenant identity is taken from the verified token, never from a request body or actor header.
- Tenant-scoped idempotency and database queries.
- PostgreSQL transaction-level advisory locks for serialized state mutations; external I/O runs outside the transaction.
- Webhook targets are administrator-configured HTTPS URLs; payloads cannot set a destination URL or headers.
- Public DNS/IP validation, IP pinning with TLS hostname verification, no redirect following, bounded timeouts, HMAC-SHA256 signatures, tenant allowlists, and stable idempotency keys for outbound webhooks.
- Credential-like fields and bearer strings are redacted in API execution/audit responses.
- Browser console uses OIDC Authorization Code with PKCE, a public client, no client secret, and keeps the access token in page memory only.
- Human approval is escalated for high/critical risk, destructive actions, and large blast-radius requests.
- Streaming request-body size limits, including chunked requests; configure ingress limits too.
- Parameterized SQL, database connection health checks, and bounded connection pools.
- No secret values or tracebacks are included in public execution failures.
- Security response headers, optional allowlisted CORS, and trusted-host validation.

## Required deployment controls

Use TLS at the ingress, validate forwarded-header handling, store database credentials and identity-provider settings in a secret manager, restrict network access to PostgreSQL, enforce proxy-level rate/body/time limits, enable database backups and restore drills, and monitor authentication failures and administrative operations.

The local built-in examples are simulations; webhook-dispatch is a real outbound adapter. Do not enable a connector without a fixed HTTPS allowlist, tenant allowlist, environment-held secret, downstream signature verification, durable idempotency, timeout/retry rules, and explicit approval policy.

## Known limitations

- Rate limiting, TLS termination, streaming proxy limits, connection/timeouts, and network egress policies must also be configured at the ingress and infrastructure layers.
- The built-in hash chain detects accidental or partial audit changes, but without an external signed checkpoint an administrator able to rewrite the entire database can recompute it.
- PostgreSQL advisory locks serialize NabadGate state transitions, not external systems' side effects.
- The browser console uses inline code protected by a restrictive Content Security Policy that permits only same-origin resources, HTTPS API/token connections, and no framing. Continue to treat the console as a security-sensitive UI and review future changes for XSS.
- No formal penetration test, compliance certification, or production deployment validation is claimed.
