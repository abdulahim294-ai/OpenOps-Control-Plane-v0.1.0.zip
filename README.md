# NabadGate Control Plane

**A governed execution gateway for AI agents and business automation.**

NabadGate sits between an AI agent or automation workflow and an operation that can change a business system. It evaluates policy and risk, requires separate human approval when needed, and dispatches approved requests to operator-configured HTTPS connectors.

NabadGate complements workflow engines such as n8n and Make. It does not replace them. Its value is the independent control point: identity, tenant isolation, risk gates, approvals, signed delivery, idempotency, and audit evidence.

> Version 0.3.0 — integration-ready pilot foundation. OIDC/JWT, RBAC, tenant isolation, PostgreSQL, risk gates, separation of duties, signed outbound webhooks, secret redaction, stale-execution recovery, Docker deployment, and CI are implemented and tested. This is not a security certification or a claim of completed enterprise deployment.

## The problem

An automation can be useful and still be unsafe. A workflow might close a customer ticket, send a sensitive notification, modify a CRM record, or trigger a deployment without a consistent approval trail.

NabadGate adds a policy checkpoint before that side effect:

~~~text
AI agent / n8n / Make / internal application
                    |
                    v
             NabadGate API
                    |
       OIDC identity + tenant + RBAC
                    |
           Policy + risk assessment
                    |
             Human approval?
              /           \
            yes            no
             |              |
        Approver role       |
             |              |
             +------+-------+
                    |
             Execution state
                    |
          Signed HTTPS webhook
             to fixed target
                    |
        Target verifies HMAC and
          deduplicates request
                    |
             Audit evidence
~~~

## Current capabilities

| Capability | Status |
|---|---|
| OIDC/JWT verification via JWKS | Implemented |
| Default-deny API roles | Implemented |
| Tenant-scoped API access and idempotency | Implemented |
| Policy and risk evaluation | Implemented |
| High-risk/destructive approval escalation | Implemented |
| Requester cannot approve own request | Implemented |
| PostgreSQL JSONB store and transaction advisory locks | Implemented |
| SHA-256 audit hash chain and verification endpoint | Implemented for PostgreSQL |
| Signed outbound HTTPS webhook adapter | Implemented |
| Operator-configured connector allowlist | Implemented |
| DNS public-IP checks, IP pinning, TLS hostname verification, no redirect following | Implemented |
| Stable downstream Idempotency-Key | Implemented |
| Recursive API secret-field redaction | Implemented |
| Streaming request-body limit | Implemented |
| Stale execution recovery | Implemented |
| Non-root Docker image and isolated PostgreSQL Compose deployment | Implemented |
| Native n8n node or import-ready n8n workflow | Not included |
| Basic OIDC PKCE operations console for executions and approvals | Implemented |
| Full tenant/user administration and billing console | Not included |
| Distributed worker queue / transactional outbox | Not included |
| External WORM audit archive | Not included |
| Formal penetration test or compliance certification | Not claimed |

The built-in record-event, send-notification, create-ticket, and deployment-simulation actions remain deterministic local examples. webhook-dispatch is the first real external delivery adapter. It does not accept a destination URL from the automation payload.

## Quick start

Python 3.10 or later is required.

~~~bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[dev]"
python -m unittest discover -s tests -v
python -m openops.cli.main demo
~~~

The installed command is nabadgate. The legacy openops command remains as a compatibility alias.

## Container deployment

Copy the environment template and set a PostgreSQL password plus OIDC issuer, audience, and JWKS URL:

~~~bash
cp .env.example .env
# Edit .env before starting
docker compose config --quiet
docker compose up --build -d
docker compose ps
~~~

The API is bound to 127.0.0.1:8080 by default. Put a TLS reverse proxy in front of it. PostgreSQL has no published host port and sits on an internal network. The application has a separate egress network for OIDC JWKS and configured webhook destinations. Do not commit .env; use a secret manager in managed production.

## Operations console

NabadGate includes a lightweight browser console at /console for operators and approvers. It uses the OIDC Authorization Code flow with PKCE and a public SPA client; no client secret is placed in the browser. The access token remains in page memory only. The tab-scoped session storage is used only for the one-time PKCE verifier and OAuth state. Reloading the page requires signing in again.

Configure the authorization endpoint, token endpoint, public client ID, and exact redirect URI in the identity provider. Register the same redirect URI in the provider and set the allowed web origin so the browser can call the token endpoint. The identity provider must issue an access token for the NabadGate API audience with tenant_id and roles claims. Do not use a confidential web-app client or put a client secret in the browser.

~~~text
OPENOPS_OIDC_AUTHORIZATION_ENDPOINT=https://identity.example.com/authorize
OPENOPS_OIDC_TOKEN_ENDPOINT=https://identity.example.com/oauth/token
OPENOPS_OIDC_CLIENT_ID=YOUR_PUBLIC_SPA_CLIENT_ID
OPENOPS_OIDC_REDIRECT_URI=https://nabadgate.example.com/console
OPENOPS_OIDC_SCOPE=openid profile email
~~~

See docs/CONSOLE.md for OIDC client registration and console operation.

## Identity and roles

The OIDC access token must contain iss, aud, sub, exp, iat, tenant_id, and roles. Supported roles:

- viewer: read executions and audit evidence.
- operator: create requests, run dry-runs, cancel, retry, and recover stale executions.
- approver: approve or reject pending requests.
- admin: pass API role checks.

Role and tenant claims must be issued by a trusted identity provider after authentication and membership checks. Do not map user-controlled profile fields directly to administrator roles.

## Signed webhook connector

Configure each connector on the server, not in the automation payload. Example OPENOPS_WEBHOOK_CONNECTORS_JSON:

~~~json
{
  "n8n-main": {
    "url": "https://automation.example.com/webhook/nabadgate-approved",
    "secret_env": "NABADGATE_N8N_WEBHOOK_SECRET",
    "allowed_tenants": ["tenant-demo"],
    "timeout_seconds": 8
  }
}
~~~

The environment variable named by secret_env must contain a random secret of at least 32 bytes. The automation request only supplies a connector_id and a JSON data object:

~~~json
{
  "action": "webhook-dispatch",
  "environment": "development",
  "payload": {
    "connector_id": "n8n-main",
    "data": {
      "ticket_id": "T-100",
      "operation": "close-ticket"
    }
  }
}
~~~

webhook-dispatch always requires human approval. The outbound request uses HTTPS, a fixed administrator-configured URL, a tenant allowlist, public DNS/IP validation, IP-pinned TLS, no redirects, bounded timeout, HMAC-SHA256 signature, and an idempotency key equal to the execution ID. The receiving system must verify the signature and deduplicate that key before performing side effects. See docs/WEBHOOKS.md.

## API endpoints

| Method | Endpoint | Role |
|---|---|---|
| GET | /health | Public |
| GET | /health/live | Public |
| GET | /health/ready | Public |
| GET | /runs | viewer / operator / approver |
| POST | /runs | operator |
| POST | /dry-runs | operator |
| GET | /runs/{id} | viewer / operator / approver |
| GET | /runs/{id}/audit | viewer / operator / approver |
| GET | /runs/{id}/audit/verify | viewer / operator / approver |
| POST | /runs/{id}/approve | approver |
| POST | /runs/{id}/reject | approver |
| POST | /runs/{id}/cancel | operator / approver |
| POST | /runs/{id}/retry | operator |
| POST | /runs/{id}/recover | operator |

Protected routes require an OIDC bearer token. Mutating run creation requires an Idempotency-Key of 8–200 characters. API responses redact common credential-like fields, but clients should still avoid sending long-lived secrets in action data.

## Execution recovery and delivery semantics

External network I/O is not performed while holding a PostgreSQL transaction or advisory lock. The execution record is marked EXECUTING before dispatch. If the process dies during a delivery, the record can remain in that state. After the configured stale threshold (default 90 seconds), an operator can call the recover endpoint, then retry.

A retry may repeat the outbound request. Therefore the receiving connector must persist and deduplicate Idempotency-Key before doing any side effect. NabadGate does not claim exactly-once execution across an arbitrary external system, and this release does not include an automatic worker or reconciler.

## Security and operational boundaries

- SQLite is for local development and tests; use PostgreSQL for multi-instance deployments.
- PostgreSQL advisory locks serialize protected state transitions but do not make third-party side effects exactly-once.
- The audit hash chain is tamper-evident; an administrator who can rewrite the entire database can recompute an unanchored chain. Export signed checkpoints to independently administered WORM storage for stronger evidence.
- Enforce TLS, streaming body limits, rate limits, timeouts, network egress restrictions, backups, and restore drills at deployment ingress/infrastructure.
- No formal penetration test, SOC 2 report, ISO certification, or regulatory compliance attestation is claimed.

## Commercial evaluation

The repository's public source is under PolyForm Noncommercial License 1.0.0. Commercial business use or commercial hosting requires a separate written license from the rights holder. A prospective customer should not treat a public source-code checkout as permission to deploy it in a commercial workflow.

Commercial pilot and licensing enquiries: abdulahim294@gmail.com

NabadGate is a working product name. Trademark and domain clearance have not been completed. The GitHub repository retains its historical OpenOps slug during this evaluation; the product branding is being separated to avoid confusion with the unrelated OpenOps FinOps platform.

## Documentation

- docs/WEBHOOKS.md
- docs/DEPLOYMENT.md
- docs/API.md
- docs/ARCHITECTURE.md
- docs/OPERATIONS.md
- SECURITY.md
- THREAT-MODEL.md
- PILOT-OFFER.md
- SALES-ONE-PAGER.md
