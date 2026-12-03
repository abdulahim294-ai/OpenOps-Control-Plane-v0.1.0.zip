# Operations

## Local development

~~~bash
python -m pip install -e ".[dev]"
python -m openops.cli.main demo
python -m openops.cli.main serve
~~~

Local mode uses SQLite and is for development, tests, and deterministic demos. It does not provide distributed locks or multi-instance safety.

## Production mode

Set OPENOPS_ENV=production and OPENOPS_DATABASE_URL before starting the API. Production startup fails if PostgreSQL is not configured. Configure OIDC issuer, audience, and JWKS URL; protected routes fail closed without them.

Configure outbound connector targets and their secret environment variables only when enabling the signed webhook adapter. Use a secret manager in managed deployments.

## Monitoring

Monitor /health/live for process liveness and /health/ready for storage readiness. Monitor authentication and authorization failures, database pool waits, latency, failed executions, pending approvals, stale EXECUTING records, and audit verification failures.

Do not expose payloads, bearer tokens, Authorization headers, database URLs, or adapter secrets in logs.

## Delivery recovery

External calls run after the EXECUTING state has been committed and without holding a DB transaction. A process crash can leave an execution in EXECUTING. After OPENOPS_EXECUTION_STALE_SECONDS (default 90 seconds), an operator with the operator role can call /runs/{id}/recover; only then can /runs/{id}/retry be called.

Retries reuse the same execution ID as the downstream Idempotency-Key. The receiver must durably deduplicate this key. Without downstream deduplication, a retry could repeat a business action.

## Backups and audit

Back up PostgreSQL with encryption and point-in-time recovery. Test restoration at a defined cadence. Audit hash chains are tamper-evident, not immutable against a privileged full-database rewrite. Export signed checkpoints to independently administered WORM storage.

## Current limitations

There is a lightweight OIDC PKCE operations console, but no full tenant/user administration, billing, or connector lifecycle console. There is no native n8n node, distributed worker queue, transactional outbox, autoscaler, external connector catalog, secrets vault, immutable archive, or compliance certification. The signed webhook adapter is synchronous. Schema migrations and full HA/failover remain deployment work.

## Roadmap

- Versioned PostgreSQL migrations and rollback tooling.
- Transactional outbox and distributed worker service.
- Native n8n node and connector SDK.
- Signed audit checkpoints and WORM export adapters.
- OpenTelemetry metrics/traces.
- Connector lifecycle management and administrative console.
