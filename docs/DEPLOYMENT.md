# Deployment guide

This guide describes the minimum production deployment shape. It does not replace a security review or an organization-specific runbook.

## Container deployment

The repository includes a non-root Dockerfile and a Compose stack for NabadGate plus PostgreSQL. Copy `.env.example` to `.env`, set a unique database password and the OIDC issuer/audience/JWKS URL, then run `docker compose up --build -d`. The API port binds to `127.0.0.1:8080`; terminate TLS at a reverse proxy and restrict access to that proxy. PostgreSQL is not published on the host and sits on an internal Docker network. The application has a separate egress network for fetching OIDC JWKS and sending approved webhook requests. Configure OPENOPS_WEBHOOK_CONNECTORS_JSON with fixed connector URLs and allowed tenant IDs; each connector secret_env must name a secret provided to the application container. Use an empty object when no outbound connectors are enabled. The Compose `.env` mechanism is a local deployment convenience, not a substitute for a managed secret store in production. URL-encode reserved characters in the PostgreSQL password when it is interpolated into `OPENOPS_DATABASE_URL`.

## 1. Identity provider

Configure an OIDC provider to issue access tokens for the NabadGate API audience. Tokens must contain:

- iss: the exact issuer URL configured in OPENOPS_OIDC_ISSUER.
- aud: OPENOPS_OIDC_AUDIENCE.
- sub: stable user or workload identity.
- exp and iat.
- tenant_id: trusted tenant identifier.
- roles: an array of roles from viewer, operator, approver, or admin.

Publish the provider's JWKS endpoint. Do not map user-controlled profile attributes directly into authorization roles.

## 2. PostgreSQL

Create a dedicated database and least-privilege application role. The application role needs to create/alter the NabadGate tables during first startup and then perform CRUD on the NabadGate tables; for stricter environments, run schema creation as a migration job and remove DDL permissions from the runtime role.

Set OPENOPS_DATABASE_URL to a PostgreSQL 14+ URL using the psycopg driver:

postgresql+psycopg://USER:PASSWORD@HOST:5432/nabadgate

Use private networking, TLS to the database, encrypted backups, and tested point-in-time recovery. Avoid placing the URL in source control or shell history.

## 3. API environment

~~~bash
OPENOPS_ENV=production
OPENOPS_DATABASE_URL=postgresql+psycopg://...
OPENOPS_OIDC_ISSUER=https://identity.example.com/
OPENOPS_OIDC_AUDIENCE=openops-api
OPENOPS_OIDC_JWKS_URL=https://identity.example.com/.well-known/jwks.json
OPENOPS_OIDC_AUTHORIZATION_ENDPOINT=https://identity.example.com/authorize
OPENOPS_OIDC_TOKEN_ENDPOINT=https://identity.example.com/oauth/token
OPENOPS_OIDC_CLIENT_ID=YOUR_PUBLIC_SPA_CLIENT_ID
OPENOPS_OIDC_REDIRECT_URI=https://nabadgate.example.com/console
OPENOPS_OIDC_SCOPE=openid profile email
OPENOPS_ALLOWED_HOSTS=ops.example.com
OPENOPS_CORS_ORIGINS=https://console.example.com
OPENOPS_OIDC_ROLES_CLAIM=roles
OPENOPS_OIDC_TENANT_CLAIM=tenant_id
OPENOPS_MAX_BODY_BYTES=1048576
OPENOPS_EXECUTION_STALE_SECONDS=90
OPENOPS_WEBHOOK_CONNECTORS_JSON='{}'
NABADGATE_N8N_WEBHOOK_SECRET=<secret-manager-value>
OPENOPS_ENABLE_DOCS=false
~~~

The application fails at startup in production if PostgreSQL is not configured. Protected endpoints return 503 if OIDC settings are incomplete. The browser console additionally requires the authorization endpoint, token endpoint, public SPA client ID, and registered redirect URI. Register the console origin for token-endpoint CORS at the identity provider. Use a public client with Authorization Code and PKCE (S256); do not configure a browser client secret.

## 4. Network and ingress

Terminate TLS at a maintained ingress/reverse proxy. Set a strict streaming request-body limit, rate limits, idle/read/write timeouts, connection limits, and request ID propagation at the ingress. Do not trust client-supplied forwarded headers; enable proxy-header support only for known proxy IP ranges and a correctly configured trusted-proxy setting.

Allow inbound API traffic only from intended clients. Allow database traffic only from the application and approved operational networks.

## 5. Operations

- Use a secret manager for OIDC and database credentials.
- Rotate credentials and signing keys according to your identity provider's process.
- Alert on repeated 401/403 responses, database pool exhaustion, readiness failures, approval backlog, and repeated execution failures.
- Back up PostgreSQL and test restore procedures.
- Export signed audit checkpoints to an independent immutable system.
- Deploy at least two API instances only after the PostgreSQL failover and connection-pool limits are designed.
- Add a worker queue only when a real asynchronous execution requirement and delivery semantics are specified.

## 6. Release checklist

- [ ] OIDC issuer, audience, JWKS, role claim, and tenant claim tested with real tokens.
- [ ] PostgreSQL migrations and application permissions validated.
- [ ] Cross-tenant access tests pass.
- [ ] Duplicate idempotency requests tested across multiple API instances.
- [ ] Concurrent approval/retry tests pass against PostgreSQL.
- [ ] Ingress TLS, body limit, rate limits, and timeouts configured.
- [ ] Backups and restoration tested.
- [ ] Audit chain checkpoint export configured.
- [ ] Adapter credentials are least privilege and held outside source control.
- [ ] Threat model and operational runbooks reviewed by the deploying organization.
