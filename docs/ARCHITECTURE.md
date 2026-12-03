# Architecture

NabadGate is a policy-gated execution gateway. It is designed to sit between an AI agent/automation platform and a side-effecting connector.

## Request path

1. FastAPI receives a bounded request.
2. OIDCVerifier validates a signed JWT using the configured JWKS endpoint and verifies issuer, audience, time claims, and subject.
3. Default-deny role authorization is applied.
4. The verified tenant claim scopes reads, approvals, idempotency, and connector allowlists.
5. The domain service validates the action and payload before persisting a request.
6. Policy and risk decide whether execution is blocked, auto-approved, or held for human approval.
7. The executor records EXECUTING under a database transaction and releases the transaction before external network I/O.
8. The adapter sends a signed HTTPS request to an operator-configured connector. The execution ID is the stable downstream idempotency key.
9. The result is persisted and audit evidence is appended.

## Storage backends

- Store (SQLite) is for local development and single-process tests only.
- PostgresStore is the deployment backend. It uses SQLAlchemy 2.x and psycopg 3, JSONB records, tenant indexes, a unique tenant/idempotency index, and transaction-level advisory locks.

PostgreSQL is recommended for multi-instance deployments, but database availability, backups, replicas, failover, access policy, schema migration, and capacity remain deployment responsibilities.

## Concurrency and side effects

PostgreSQL advisory transaction locks serialize approval, rejection, cancellation, expiry, retry, and state transitions across application instances. The state is marked EXECUTING before an adapter is called; the application does not hold a DB transaction while waiting for the downstream HTTP request.

A process interruption can leave an execution in EXECUTING. An operator can recover it after the stale threshold and retry. That retry can repeat a request; receivers must durably deduplicate the stable execution ID before applying a side effect. This is not exactly-once execution.

## Webhook security

Targets are configured by the deployment operator. Payloads contain only connector ID and JSON data; they cannot choose arbitrary hosts or headers. The adapter validates HTTPS, checks public DNS, pins the resolved IP while preserving TLS hostname verification, follows no redirects, enforces time/body limits, and signs the exact raw request body with HMAC-SHA256. The secret is resolved from the environment at execution time.

## Audit integrity

Each PostgreSQL audit record contains a sequence number, previous hash, and SHA-256 digest over canonical event fields. The verification endpoint recomputes the chain. For stronger evidence, export signed checkpoints to an independently administered WORM system. A privileged actor able to rewrite the entire database can recompute an unanchored chain.

## Extension boundary

Future connectors must use least-privilege credentials, validate payloads, define timeouts, preserve idempotency, redact secrets, and provide compensation semantics where possible. Never run arbitrary shell commands from untrusted payloads.
