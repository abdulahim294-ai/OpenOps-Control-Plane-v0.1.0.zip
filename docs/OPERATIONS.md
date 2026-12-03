# Operations

## Local run

~~~bash
python -m pip install -e ".[dev]"
python -m openops.cli.main demo
python -m openops.cli.main serve
~~~

Local mode uses SQLite and is for development, tests, and deterministic demos. It does not provide distributed locks or multi-instance safety.

## Production mode

Set OPENOPS_ENV=production and OPENOPS_DATABASE_URL before starting the CLI/API. Production startup fails if PostgreSQL is not configured. Configure OIDC issuer, audience, and JWKS URL; protected routes fail closed without them.

## Monitoring

Monitor /health/live for process liveness and /health/ready for storage readiness. Monitor authentication and authorization failures, database pool waits, latency, failed executions, pending approvals, and audit verification failures.

Do not expose payloads, bearer tokens, Authorization headers, database URLs, or adapter secrets in logs.

## Backups and audit

Back up PostgreSQL with encryption and point-in-time recovery. Test restoration at a defined cadence. Audit hash chains are tamper-evident, not immutable against a privileged full-database rewrite. Export signed checkpoints to independently administered WORM storage.

## Current limitations

There is no built-in distributed queue, worker autoscaler, external action connector, SSO user-management UI, secrets vault, immutable archive, or compliance certification. These are deployment/extension work, not implemented features.

## Roadmap

- Schema migrations and rollback tooling.
- Transactional outbox and distributed worker service.
- Signed audit checkpoints and WORM export adapters.
- OpenTelemetry metrics/traces.
- External policy-as-code integration.
- Connector SDK with sandboxing, secret scoping, retries, and idempotency contracts.
