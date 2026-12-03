# OpenOps Control Plane

**Policy-first governance for automation and AI execution.**

OpenOps sits between an automation proposal and the action that may change a real system. It evaluates policy and risk, requires a verified human approval when needed, protects against duplicate requests, executes through constrained adapters, and records a traceable audit history.

> **Version 0.2.0 — production-hardening foundation.** This release adds OIDC/JWT authentication, role-based access control, tenant-aware API access, and PostgreSQL storage with transaction-scoped execution locks. It is not a security certification and is not production-ready until the deployment requirements below are configured and validated in the target environment.

## Why OpenOps

Automation platforms are good at deciding what they want to do. OpenOps is the control layer that decides whether they are allowed to do it.

- **Policy before side effects:** unknown actions are denied; production, sensitive, high-risk, and destructive operations require human approval.
- **Human-in-the-loop:** approval, rejection, cancellation, expiry, and retry are explicit state transitions; the requester cannot approve their own request.
- **Verified identity:** API requests use OIDC-issued JWTs validated against a configured JWKS endpoint.
- **Least privilege:** roles are checked independently for read, execute, and approve operations.
- **Tenant isolation:** API access is constrained to the tenant in the verified identity token.
- **Duplicate protection:** idempotency keys are scoped to a tenant and protected by database uniqueness.
- **Distributed coordination:** PostgreSQL transaction-level advisory locks serialize approval and retry transitions across API instances.
- **Audit evidence:** PostgreSQL audit events use a per-execution SHA-256 hash chain with a verification endpoint.
- **Safe by default:** built-in actions are deterministic local simulations; no shell execution or live third-party side effects are included.

## Execution model

~~~text
Automation / AI proposal
          |
          v
  OIDC-authenticated API
          |
          v
  Tenant + RBAC authorization
          |
          v
  Input validation -> Policy -> Risk
          |
       Approval?
       /      \
     yes       no
      |         |
Human decision |
      |         |
      +----+----+
           |
           v
  Idempotency + transactional state
           |
           v
     Safe action adapter
           |
           v
  Audit event chain + evidence
~~~

## Current capabilities

| Area | 0.2.0 |
|---|---|
| Deterministic policy and risk evaluation | Implemented |
| Approval/rejection/cancellation/expiry/retry state machine | Implemented |
| OIDC/JWT verification with JWKS | Implemented |
| Role-based API authorization | Implemented |
| Tenant-aware API reads and actions | Implemented |
| SQLite local development adapter | Implemented |
| PostgreSQL storage adapter | Implemented |
| Transaction-scoped advisory locks for protected transitions | Implemented |
| Tenant-scoped idempotency | Implemented |
| PostgreSQL hash-chained audit records | Implemented |
| Audit-chain verification endpoint | Implemented |
| Built-in live cloud/CRM/CI/CD integrations | Not included |
| Distributed worker queue and HA deployment | Deployment-specific extension |
| Immutable external/WORM audit archive | Deployment-specific extension |
| Security certification / compliance attestation | Not claimed |

## Quick start: local development

Python 3.10 or later is required.

~~~bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[dev]"
python -m unittest discover -s tests
python -m openops.cli.main demo
~~~

## Container deployment

A non-root container image and Compose deployment are provided. Copy `.env.example` to `.env`, set strong database credentials and valid OIDC issuer/audience/JWKS values, then run:

~~~bash
cp .env.example .env
# Edit .env and set the required values
docker compose up --build -d
docker compose ps
~~~

The API port is bound to loopback by default. Put a TLS reverse proxy in front of it. PostgreSQL has no published host port and is isolated on an internal network. Do not commit `.env`; for managed production deployments, inject secrets from a secret manager instead.

Start the API locally:

~~~bash
export OPENOPS_DB=./openops.db
python -m openops.cli.main serve
~~~

The HTTP API fails closed for protected routes when OIDC is not configured. The local CLI and deterministic demo remain available for development.

## Production configuration

Use PostgreSQL and a real OIDC provider. Never expose the local SQLite configuration or disable authentication to make a deployment appear healthy.

Required environment:

~~~bash
OPENOPS_ENV=production
OPENOPS_DATABASE_URL=postgresql+psycopg://USER:PASSWORD@HOST:5432/openops
OPENOPS_OIDC_ISSUER=https://identity.example.com/
OPENOPS_OIDC_AUDIENCE=openops-api
OPENOPS_OIDC_JWKS_URL=https://identity.example.com/.well-known/jwks.json
OPENOPS_ALLOWED_HOSTS=ops.example.com
OPENOPS_CORS_ORIGINS=https://console.example.com
OPENOPS_OIDC_ROLES_CLAIM=roles
OPENOPS_OIDC_TENANT_CLAIM=tenant_id
OPENOPS_MAX_BODY_BYTES=1048576
~~~

See Deployment and Operations documentation for database setup, TLS, secrets, backups, migration, monitoring, and rollout requirements.

### Roles

The token must contain a sub, tenant_id, and roles claim. Supported roles:

- **viewer:** read executions and audit records.
- **operator:** create/dry-run executions, cancel, and retry.
- **approver:** approve or reject pending executions.
- **admin:** administrative override for the API's role checks.

A role name is not a substitute for organization policy. Configure the identity provider so that roles and tenant claims are issued only after trusted authentication and group/organization membership checks.

### API

| Method | Endpoint | Required role |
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

Mutation requests require an Authorization Bearer token and a unique Idempotency-Key header of 8–200 characters.

## Security boundaries

OpenOps is a control plane, not a magic guarantee that all downstream systems are safe. Adapter authors must implement their own least-privilege credentials, bounded timeouts, idempotent downstream operations, input validation, and safe compensation semantics.

PostgreSQL advisory locks coordinate state-changing service operations across instances. They do not make arbitrary external side effects exactly-once. A worker crash between a downstream side effect and a database commit still requires a downstream idempotency key or reconciliation process.

A hash chain detects changes to the stored audit sequence when verified against a trusted checkpoint. A database administrator who can rewrite all rows can also recompute an unanchored chain. For stronger evidence, export signed checkpoints to a separately administered immutable/WORM system.

The API enforces the declared Content-Length limit. The reverse proxy or ingress must also enforce a streaming body-size limit, request rate limits, TLS, and connection/time limits.

## Licensing

OpenOps 0.2.0 is distributed under the **PolyForm Noncommercial License 1.0.0**. The license permits noncommercial purposes, specified personal/research/hobby uses without anticipated commercial application, and use by the categories of organizations listed in the license (including charities, educational institutions, public research, public safety or health, environmental protection, and government organizations). Uses outside those permitted purposes—including commercial use by a business, commercial hosting, resale, or commercial embedding—require separate written permission from the rights holder. The license text controls; this summary is not legal advice.

**Commercial licensing enquiries:** abdulahim294@gmail.com

The 0.1.0 archive was previously published under Apache-2.0. See NOTICE-LICENSING.md for the forward-looking license transition. The license is a legal use restriction; source code cannot reliably determine a user's commercial intent or prevent every unauthorized use.

## Contributing and security

- Contributing guide
- Security policy
- Threat model
- Architecture
- API reference

Please do not disclose security vulnerabilities in public issues. Contact the maintainer at **abdulahim294@gmail.com**.
