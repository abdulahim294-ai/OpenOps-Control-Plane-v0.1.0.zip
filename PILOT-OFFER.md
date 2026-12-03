# NabadGate initial paid pilot — scope and pricing

This is a proposed offer for negotiation, not a signed contract, confirmed purchase, or promise of a customer outcome.

## Objective

Validate one approval-gated business automation in a customer's non-production environment and determine whether NabadGate should be adopted for additional workflows.

## Included scope

1. One isolated NabadGate deployment using the customer's PostgreSQL and OIDC settings.
2. One tenant and one operator/approver role mapping.
3. One fixed, signed HTTPS webhook connector.
4. One workflow request path from the customer's automation platform to NabadGate.
5. The included browser console configured for the customer's OIDC public client, with operator and approver sign-in.
6. One approval-required scenario and two negative tests (self-approval denial and invalid connector/tenant rejection).
7. Audit record export and hash-chain verification demonstration.
8. Deployment notes, handover, and one operator walkthrough.

## Excluded scope

- Production deployment that changes customer data or moves money.
- Multiple tenants, multiple connectors, or multiple workflows.
- Native n8n node, full tenant-management/billing console, mobile app, or custom identity-provider development. A basic OIDC operations console is included.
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

These are proposed founder pricing decisions, not validated willingness-to-pay. A November 2026 market report tracked 985 AI automation agencies; 109 published USD starting prices, with a USD 2,500 median and a USD 1,000–5,000 middle range. Its n8n-focused subset reported a USD 2,000 median among 44 priced agencies. These are broad agency service starting prices, not a directly comparable one-connector pilot, and they do not validate NabadGate demand or valuation. The proposed USD 950 is deliberately a discounted first-customer pilot because the product has no production references yet.

## Acceptance checklist

- Operator token can create a tenant-scoped request.
- A request requiring approval enters AWAITING_APPROVAL.
- The request owner cannot approve the same execution.
- An authorized approver can approve the pending execution.
- NabadGate sends a signed webhook only to the configured target.
- Receiver verifies HMAC and rejects stale or invalid signatures.
- Receiver durably deduplicates the stable Idempotency-Key before applying side effects.
- Audit-chain verification passes in PostgreSQL.
- Credential-like fields are redacted from API responses.
- No production side effect is performed during the pilot.

## Licensing and ownership

The public source for version 0.3.0 is distributed under PolyForm Noncommercial License 1.0.0. A commercial customer must receive a separate written commercial pilot license from the rights holder for the agreed deployment and purpose. The public noncommercial license does not itself grant a business customer permission to deploy this software commercially.

This pilot offer does not sell or transfer source-code ownership or intellectual property. Any broader license, resale, source transfer, exclusivity, or perpetual rights requires a separate negotiated agreement and legal review.

Commercial enquiries: abdulahim294@gmail.com
