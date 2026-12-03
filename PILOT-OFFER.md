# AmanahOps initial paid pilot — scope and pricing

This is a proposed offer for negotiation, not a signed contract, confirmed purchase, or promise of a customer outcome.

## Objective

Validate one approval-gated business automation in a customer's non-production environment and determine whether AmanahOps should be adopted for additional workflows.

## Included scope

1. One isolated AmanahOps deployment using the customer's PostgreSQL and OIDC settings.
2. One tenant and one operator/approver role mapping.
3. One fixed, signed HTTPS webhook connector.
4. One workflow request path from the customer's automation platform to AmanahOps.
5. The included browser console configured for the customer's OIDC public client, with operator and approver sign-in.
6. One approval-required scenario and two negative tests (self-approval denial and invalid connector/tenant rejection).
7. Audit record export and hash-chain verification demonstration.
8. Deployment notes, handover, and one operator walkthrough.

## Excluded scope

- Production deployment that changes customer data or moves money.
- Multiple tenants, multiple connectors, or multiple workflows.
- Native n8n node, graphical console, mobile app, or custom identity-provider development.
- 24/7 support, SLA, incident response, formal compliance certification, penetration testing, or independent audit.
- Custom adapters beyond the one webhook connector.
- Source-code sale, intellectual-property assignment, exclusivity, perpetual rights, or sublicensing.

## Proposed price

**Initial quote: USD 950 fixed scope.**

**Negotiation range: USD 750–900.**

**Hard floor for the complete scope: USD 600.** Below that, reduce the deliverables and offer a paid discovery session rather than an implementation project.

Recommended payment terms:
- 50% deposit when the pilot scope and separate commercial pilot license are signed.
- 50% after the agreed acceptance checklist is demonstrated.
- No production credentials or production write access before acceptance and explicit written authorization.

These are suggested founder pricing decisions. A published 2026 market survey of 43 AI automation agencies that publish prices reported a USD 2,500 median project price, with the middle half between USD 1,000 and USD 5,000. This is a broad market reference only; it does not validate AmanahOps demand or pricing.

## Acceptance checklist

- Operator token can create a tenant-scoped request.
- A request requiring approval enters AWAITING_APPROVAL.
- The request owner cannot approve the same execution.
- An authorized approver can approve the pending execution.
- AmanahOps sends a signed webhook only to the configured target.
- Receiver verifies HMAC and rejects stale or invalid signatures.
- Receiver durably deduplicates the stable Idempotency-Key before applying side effects.
- Audit-chain verification passes in PostgreSQL.
- Credential-like fields are redacted from API responses.
- No production side effect is performed during the pilot.

## Licensing and ownership

The public source for version 0.3.0 is distributed under PolyForm Noncommercial License 1.0.0. A commercial customer must receive a separate written commercial pilot license from the rights holder for the agreed deployment and purpose. The public noncommercial license does not itself grant a business customer permission to deploy this software commercially.

This pilot offer does not sell or transfer source-code ownership or intellectual property. Any broader license, resale, source transfer, exclusivity, or perpetual rights requires a separate negotiated agreement and legal review.

Commercial enquiries: abdulahim294@gmail.com
