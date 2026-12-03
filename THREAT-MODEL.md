# Threat model

## Assets

Execution authority, approval decisions, tenant data, idempotency state, database credentials, audit records, and adapter credentials added by deployment owners.

## Trust boundaries

1. Untrusted automation proposer to authenticated API.
2. Identity provider to JWT verification.
3. Verified principal to role and tenant authorization.
4. Policy/risk evaluation to approval decision.
5. Approved OpenOps execution to adapter and downstream service.
6. Application service to PostgreSQL.
7. Audit records to external evidence/archive systems.

## Primary threats and controls

| Threat | Control | Residual risk |
|---|---|---|
| Forged actor header | Actor comes from verified JWT subject | Compromised identity provider/token |
| Stolen or invalid token | JWKS signature, issuer, audience and time validation | Token theft before expiry |
| Role escalation | Default-deny role checks | Misconfigured identity-provider claims |
| Cross-tenant access | Tenant claim drives API queries and idempotency namespace | Incorrect token claim mapping or unscoped custom adapters |
| Duplicate requests | Tenant-scoped database uniqueness | Downstream side effects need their own idempotency |
| Concurrent approvals | PostgreSQL transaction-level advisory lock | Not a distributed exactly-once guarantee for external side effects |
| Audit alteration | Per-execution hash chain and verification | Full-database rewrite without external checkpoint |
| Oversized request | Content-Length limit and ingress limit requirement | Chunked body must be bounded at ingress |
| SQL injection | SQLAlchemy bound parameters | Unsafe SQL in future extensions |
| Secret exposure | No tokens or credentials are written into audit events by core API | Deployment logs and custom adapters require review |

## Explicit non-goals

The current release does not provide an immutable WORM audit service, a distributed job queue, end-to-end exactly-once external execution, a policy-language sandbox, a secrets vault, a security certification, or automatic detection of commercial use.
