# NabadGate API reference

Protected routes require an OIDC JWT in an Authorization Bearer header. Run creation and dry-run requests require an Idempotency-Key.

## Browser console and public configuration

- GET /console — serves the browser operations console when the OIDC public SPA client is configured.
- GET /auth/config — returns only public OIDC client configuration (issuer endpoints, public client ID, redirect URI, scope, and API audience). It does not return secrets.

The browser uses Authorization Code with PKCE. Register the exact redirect URI and allowed web origin in the OIDC provider. Configure the API to validate access tokens for the configured audience. The access token stays in page memory; a page reload requires a new sign-in.

## Public health

- GET /health
- GET /health/live
- GET /health/ready

## Execution

- POST /runs — create a request; auto-execute only when policy and risk permit. Requires operator.
- POST /dry-runs — evaluate policy/risk and persist a dry-run. Requires operator.
- GET /runs — list the current tenant's most recent 1,000 executions. Requires viewer, operator, or approver.
- GET /runs/{id} — read an execution within the authenticated tenant.
- GET /runs/{id}/audit — read audit events within the authenticated tenant.
- GET /runs/{id}/audit/verify — verify the PostgreSQL audit hash chain.
- POST /runs/{id}/approve — approve a pending execution. Requires approver; requester self-approval is rejected.
- POST /runs/{id}/reject — reject a pending execution. Requires approver.
- POST /runs/{id}/cancel — cancel an eligible pending, failed, or timed-out execution. Requires operator or approver.
- POST /runs/{id}/retry — retry a failed or timed-out execution. Requires operator.
- POST /runs/{id}/recover — mark an old EXECUTING record TIMED_OUT after the stale threshold. Requires operator.
- GET /console — operations console, enabled only with OIDC public SPA settings.
- GET /auth/config — public OIDC client configuration, no secrets.

## Request body

~~~json
{
  "action": "webhook-dispatch",
  "payload": {
    "connector_id": "n8n-main",
    "data": {
      "ticket_id": "T-100",
      "operation": "close-ticket"
    }
  },
  "environment": "development",
  "source": "n8n"
}
~~~

Allowed environments: development, staging, production. Extra top-level request fields are rejected. The actor and tenant are derived from the verified token, not accepted from the request body.

## Headers

~~~http
Authorization: Bearer <OIDC-JWT>
Idempotency-Key: workflow-event-000123
Content-Type: application/json
~~~

Idempotency-Key length: 8–200 characters. The API hashes it with the verified tenant identifier before persistence.

## Webhook connector configuration

OPENOPS_WEBHOOK_CONNECTORS_JSON is an operator-managed JSON object mapping connector IDs to fixed HTTPS URLs, secret_env names, tenant allowlists, and optional timeouts. The secret itself is never stored in the connector JSON; it is read from the named environment variable at execution time.

Only connector_id and data are accepted from the payload. Arbitrary URLs, credentials, headers, and redirects are not accepted from an automation request. The action is always approval-gated and its response includes only delivery status, connector ID, HTTP status, and the stable execution idempotency key.

The receiver should verify X-NabadGate-Signature as HMAC-SHA256 over timestamp + "." + raw_request_body, reject stale timestamps (recommended maximum skew: 5 minutes), compare signatures in constant time, and persist Idempotency-Key to deduplicate before side effects.

## Role behavior

- viewer: read access only.
- operator: create, dry-run, cancel, retry, and stale recovery.
- approver: approve/reject and read.
- admin: may pass API role checks.

Configure role claims in the identity provider. Do not issue admin to automation identities.

## Error responses

Authentication failures return 401. Insufficient roles return 403. Unknown or cross-tenant execution IDs return 404. Invalid action payloads return 422. Invalid state transitions return 409. Body-limit violations return 413. Missing OIDC configuration returns 503 for protected routes.

API responses redact common secret-like keys such as passwords, tokens, authorization headers, API keys, and credentials. This is defense in depth, not a substitute for avoiding secrets in action payloads.
