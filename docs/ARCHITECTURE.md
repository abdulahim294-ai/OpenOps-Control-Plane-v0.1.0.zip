# Architecture

OpenOps separates identity, authorization, policy, risk, approval, persistence, execution, and evidence.

## Request path

1. FastAPI receives a request.
2. OIDCVerifier validates a signed JWT using the configured JWKS endpoint and checks issuer, audience, expiry, issue time, and subject.
3. Role authorization applies default-deny rules.
4. The verified tenant claim scopes data access and idempotency.
5. The domain service validates the request, evaluates policy and risk, and determines whether a human decision is required.
6. PostgreSQL provides durable state, tenant-scoped idempotency, and advisory transaction locks for protected state mutations.
7. The action adapter executes only after the approval gate.
8. Audit events are appended to a per-execution hash chain.

## Storage backends

- Store (SQLite) is for local development and single-process tests only.
- PostgresStore is the deployment backend. It uses SQLAlchemy 2.x and psycopg 3, JSONB records, tenant indexes, a unique tenant/idempotency index, and transaction-level advisory locks.

PostgreSQL is the recommended production backing store, but database availability, backups, replicas, failover, access policy, and capacity remain deployment responsibilities.

## Concurrency model

The PostgreSQL execution_lock holds a database transaction while a service transition is checked and written. A PostgreSQL advisory transaction lock keyed by execution ID serializes approvals, rejections, cancellation, expiry, and retry across application instances. Idempotency is enforced by a unique index rather than an in-memory cache.

This does not make a non-transactional external side effect exactly-once. Integrations must pass a stable downstream idempotency key and reconcile ambiguous outcomes.

## Audit integrity

Each PostgreSQL audit record contains a sequence number, previous hash, and SHA-256 digest over canonical event fields. The audit verification endpoint recomputes the chain. For an evidence-grade guarantee, export signed periodic checkpoints to an independent WORM or separately administered storage system.

## Extension boundary

Adapters must validate payloads, use least-privilege credentials, define timeouts, preserve idempotency, redact secrets, and provide compensation semantics where possible. Never run arbitrary shell commands from untrusted payloads.
