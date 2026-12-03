# AmanahOps — sales one-pager

## What it is

AmanahOps is a self-hosted control point for automations and AI agents. Before a workflow can trigger a sensitive downstream action, AmanahOps applies policy and risk checks, routes the request for separate human approval when required, and sends the approved payload to a fixed, HMAC-signed HTTPS webhook.

It complements workflow engines such as n8n and Make. It does not replace them.

## Best first customer profile

The best initial customer is an automation consultancy or ICT integrator that already builds and supports n8n, CRM, ERP, or custom AI workflows for multiple clients. One integration partner can introduce the gateway to several client accounts.

Good first pilot workflows:
- Approve then close a support ticket in a test environment.
- Approve then send a customer notification to a controlled test endpoint.
- Approve then update a CRM/ERP sandbox record.
- Approve a simulated deployment or infrastructure operation.

Do not start with payments, refunds, medical decisions, identity verification, or other high-liability actions.

## Why a partner may care

- One approval and audit layer can be reused across client workflows.
- Target URLs and connector secrets are managed by the operator, not the AI prompt.
- Separate operator and approver roles reduce self-approval risk.
- A stable execution ID is sent as the downstream idempotency key.
- The partner can provide implementation, monitoring, and support around a reusable control product.

## Current boundaries

A lightweight OIDC PKCE operations console is included, but there is no full tenant/user administration or billing console, native n8n node, automatic worker queue, full connector catalog, formal security certification, or SOC 2/ISO report. The first engagement should be a scoped pilot, not a claim that AmanahOps is a finished enterprise suite.

## Proposed first paid pilot

One non-production workflow, one OIDC tenant, one fixed webhook connector, one approval policy, HMAC and idempotency demonstration, audit verification, deployment notes, and handover.

- Initial quote: USD 950 fixed scope.
- Negotiation target: USD 750–900.
- Minimum for the complete pilot: USD 600. Below that, reduce the scope and offer discovery only.
- Payment: 50% deposit at signing; 50% after the acceptance checklist is demonstrated.
- Start work only after the deposit clears and a separate written commercial pilot license is signed.

These are proposed founder prices, not validated willingness-to-pay or a third-party valuation. The offer does not include a source-code sale, IP assignment, exclusivity, or unlimited implementation.

## First outreach prospects

1. Sahal Systems, Mogadishu — potential channel partner because its public site describes partner brokering and connecting outside partners with companies and institutions. Contact: info@sahalsys.com. Website: https://sahalsys.com/contact/
2. Silicon Software & ICT Solutions, Mogadishu — technical integration prospect with ERP/CRM, cloud, and systems integration services. Contact: info@siliconsom.com. Website: https://siliconsom.com/
3. Tabaarak ICT Solutions, Mogadishu — possible software and IT security channel. Contact: info@tabaarakict.com. Website: https://tabaarakict.com/
4. Somnova, Mogadishu — possible software development and IT consulting partner. Contact: info@somnova.so. Website: https://www.somnova.so/

These are researched prospects, not confirmed buyers. No public statement was found that any of them is currently seeking to buy AmanahOps.

Commercial pilot and licensing enquiries: abdulahim294@gmail.com
