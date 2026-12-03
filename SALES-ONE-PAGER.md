# NabadGate — sales one-pager

## What it is

NabadGate is a self-hosted control point for automations and AI agents. Before a workflow can trigger a sensitive downstream action, NabadGate applies policy and risk checks, routes the request for separate human approval when required, and sends the approved payload to a fixed, HMAC-signed HTTPS webhook.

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

A lightweight OIDC PKCE operations console is included, but there is no full tenant/user administration or billing console, native n8n node, automatic worker queue, full connector catalog, formal security certification, or SOC 2/ISO report. The first engagement should be a scoped pilot, not a claim that NabadGate is a finished enterprise suite.

## Proposed first paid pilot

One non-production workflow, one OIDC tenant, one fixed webhook connector, one approval policy, HMAC and idempotency demonstration, audit verification, deployment notes, and handover.

- Initial quote: USD 950 fixed scope.
- Negotiation target: USD 750–900.
- Minimum for the complete pilot: USD 600. Below that, reduce the scope and offer discovery only.
- Payment: 50% deposit at signing; 50% after the acceptance checklist is demonstrated.
- Start work only after the deposit clears and a separate written commercial pilot license is signed.

These are proposed founder prices, not validated willingness-to-pay or a third-party valuation. The offer does not include a source-code sale, IP assignment, exclusivity, or unlimited implementation.

## First outreach prospects

1. **Silicon Software & ICT Solutions — best direct technical pilot prospect.** It publicly offers ERP/CRM, systems integration, APIs, payments and data synchronization, cloud, and enterprise software. That makes NabadGate a plausible control layer for its client automation projects. Contact: info@siliconsom.com, +252 68 554424. Website: https://siliconsom.com/contact/
2. **Sahal Systems — best channel-introduction prospect.** Its public site explicitly offers partnership brokering and connects outside partners with governments and companies. This makes it a potentially useful route to customers rather than a confirmed software buyer. Contact: info@sahalsys.com, +252 61 3743160. Website: https://sahalsys.com/contact/
3. **GKXTECH — strong integration and security prospect.** Its public catalogue emphasizes ICT integration, cybersecurity, cloud and support; its public services also describe workflow automation and software development. The business listing gives +252 61 565 0616 and KM4, Mogadishu. Website: https://www.gkxtech.com/
4. **SAHAL ICT Solutions — separate company from Sahal Systems.** It sells ERP, school systems, POS, healthcare and HR platforms, plus cloud and cybersecurity services. A governance layer could complement such products, but it may also prefer to build internally. Contact: info@sahalict.com, +252 61 499 3901 / 3903. Website: https://sahalict.com/contact/
5. **Tabaarak ICT Solutions — possible software/security channel.** Contact: info@tabaarakict.com, +252 61 591 4848. Website: https://tabaarakict.com/
6. **Somnova — possible software development and IT consulting partner.** Contact: info@somnova.so, +252 77 2243887. Website: https://www.somnova.so/contact

These are researched prospects, not confirmed buyers. No public statement was found that any of them is currently seeking to buy NabadGate or has agreed to a meeting. Prioritize SiliconSom for a paid technical pilot and Sahal Systems for a partner introduction.

Commercial pilot and licensing enquiries: abdulahim294@gmail.com

**Brand note:** NabadGate is a working product name only. A quick web search did not reveal an obvious exact software-name match, but this is not trademark, company-register, or domain clearance. The historical GitHub repository slug still contains OpenOps; the internal Python package path and OPENOPS_ environment variables also remain for compatibility with the 0.1.0 code.
