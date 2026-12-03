# Security policy

OpenOps 0.2.0 adds production-oriented security controls, but it is not a security certification and must be configured and independently reviewed before use with privileged systems.

## Reporting

Report suspected vulnerabilities privately to **abdulahim294@gmail.com**. Include the affected version, deployment mode, reproduction steps, impact, and any safe proof-of-concept. Do not include production secrets, personal data, or customer payloads.

## Security controls

- OIDC JWT verification against a configured JWKS endpoint; issuer, audience, expiry, issue time, and subject are required.
- Fixed signing algorithm allowlist (RS256, ES256); algorithm selection is not taken from untrusted configuration.
- Default-deny role checks for read, execute, and approve operations; request owners cannot approve their own executions.
- Tenant identity is taken from the verified token, never from a request body or actor header.
- Tenant-scoped idempotency and database queries.
- PostgreSQL transaction-level advisory locks for serialized state mutations.
- Human approval is escalated for high/critical risk, destructive actions, and large blast-radius requests.
- Bounded request bodies based on declared Content-Length; configure ingress streaming limits too.
- Parameterized SQL, database connection health checks, and bounded connection pools.
- No secret values or tracebacks are included in public execution failures.
- Security response headers, optional allowlisted CORS, and trusted-host validation.

## Required deployment controls

Use TLS at the ingress, validate forwarded-header handling, store database credentials and identity-provider settings in a secret manager, restrict network access to PostgreSQL, enforce proxy-level rate/body/time limits, enable database backups and restore drills, and monitor authentication failures and administrative operations.

The built-in adapters are local simulations. Do not add a privileged live integration without threat modeling, narrow-scoped credentials, timeout/retry rules, downstream idempotency, tests, and explicit approval policy.

## Known limitations

- The API body-size middleware checks declared Content-Length. Enforce streaming limits at the reverse proxy as well.
- The built-in hash chain detects accidental or partial audit changes, but without an external signed checkpoint an administrator able to rewrite the entire database can recompute it.
- PostgreSQL advisory locks serialize OpenOps state transitions, not external systems' side effects.
- No formal penetration test, compliance certification, or production deployment validation is claimed.
