# API reference

The API is a FastAPI ASGI application. Protected routes require an OIDC JWT in an Authorization Bearer header. Mutation routes require an Idempotency-Key.

## Public health

- GET /health
- GET /health/live
- GET /health/ready

## Execution

- POST /runs — create and optionally execute an approved request. Requires operator.
- POST /dry-runs — evaluate policy/risk and persist a dry-run. Requires operator.
- GET /runs — list the current tenant's most recent 1,000 executions. Requires viewer, operator, or approver.
- GET /runs/{id} — read an execution within the authenticated tenant.
- GET /runs/{id}/audit — read audit events within the authenticated tenant.
- GET /runs/{id}/audit/verify — verify PostgreSQL audit hash chain.
- POST /runs/{id}/approve — approve a pending execution. Requires approver.
- POST /runs/{id}/reject — reject a pending execution. Requires approver.
- POST /runs/{id}/cancel — cancel an eligible execution. Requires operator or approver.
- POST /runs/{id}/retry — retry a failed execution. Requires operator.

## Request body

~~~json
{
  "action": "record-event",
  "payload": {
    "event": "deployment-reviewed"
  },
  "environment": "development",
  "source": "api"
}
~~~

Allowed environments: development, staging, production. Extra fields are rejected. The actor and tenant are derived from the verified token, not accepted from the request body.

## Headers

~~~http
Authorization: Bearer <OIDC-JWT>
Idempotency-Key: deployment-approval-0001
Content-Type: application/json
~~~

Idempotency-Key length: 8–200 characters. The server hashes it with the verified tenant identifier before persistence.

## Role behavior

- viewer: read access only.
- operator: create, dry-run, cancel, and retry.
- approver: approve/reject and read.
- admin: may pass API role checks.

Configure role claims in the identity provider. Do not issue admin to automation identities.

## Error responses

Authentication failures return 401. Insufficient roles return 403. Unknown or cross-tenant execution IDs return 404. Invalid state transitions return 409. Body-limit violations return 413. Missing OIDC configuration returns 503 for protected routes.
