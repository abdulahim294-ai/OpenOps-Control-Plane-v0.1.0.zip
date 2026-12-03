# Commercial pilot license — draft template for legal review

This document is a negotiation template only. It is not a signed license, legal advice, or a substitute for review by a qualified lawyer in the relevant jurisdiction. Do not send it as a binding offer without confirming the rights holder, governing law, customer details, and the interaction with the project's existing PolyForm Noncommercial license.

## Parties

Licensor: [Rights holder's full legal name and address]

Licensee: [Customer's full legal name and address]

Effective date: [Date]

Product: AmanahOps Control Plane, version [version/commit]

## Limited pilot permission

Subject to payment and the terms below, the Licensor grants the Licensee a limited, non-exclusive, non-transferable, non-sublicensable permission to install and evaluate the specified AmanahOps version solely for the pilot described in the attached statement of work.

This permission is limited to:
- One named Licensee legal entity.
- One non-production environment.
- One tenant.
- One workflow and one configured webhook connector.
- The pilot term of [30] days.

No rights are granted to resell, host for third parties, sublicense, distribute, reverse-engineer for competing commercial products, or use the product outside the agreed pilot scope, except to the extent applicable law provides rights that cannot be excluded.

## Fees and payment

Total pilot fee: USD [amount].

Deposit: 50% due on signature.

Balance: 50% due after the written acceptance checklist is demonstrated and before any production deployment.

Work begins after the deposit is received and the technical prerequisites are supplied. Payment method, bank/transfer fees, taxes, and payment evidence must be agreed in the signed statement of work. No transfer details should be published in public source files.

## Scope and acceptance

The statement of work must identify the single workflow, environment, OIDC provider, connector target, permitted test data, acceptance criteria, exclusions, and customer owner. Any change requires a written change order and may change price and delivery dates.

The customer must verify the downstream signature and implement durable deduplication of the Idempotency-Key before enabling side effects.

## Customer responsibilities

The customer supplies and controls its OIDC tenant, PostgreSQL environment, TLS ingress, network policy, connector endpoint, and all credentials. The customer is responsible for data authorization, backups, access management, and decisions made by its workflows. Production side effects are excluded unless separately authorized in writing.

## Intellectual property

The Licensor retains ownership of AmanahOps and its pre-existing intellectual property. The Licensee retains ownership of its data, workflows, configuration, and materials it supplies. No source-code ownership, assignment, exclusivity, or rights to derivative commercial distribution are transferred by this pilot license.

Third-party components remain governed by their respective licenses and notices.

## Confidentiality and data

The parties should specify what confidential information and personal data may be processed, retention period, deletion procedure, breach contacts, and applicable data-processing terms. Do not use live personal, financial, medical, or other sensitive data in the pilot unless separately assessed and agreed.

## Warranty and liability

The product is an evaluation build and is provided without a guarantee of uninterrupted operation, security certification, regulatory compliance, or suitability for production. Any warranties, liability cap, exclusions, indemnities, and dispute terms must be negotiated and reviewed by counsel before signature.

## Term and termination

Pilot term: [30] days from the Effective Date.

Either party may terminate for material breach after [10] days' written notice and an opportunity to cure, or immediately for unauthorized access or a material security risk. On expiry or termination, the Licensee stops using the pilot build and handles data deletion/return as specified in the statement of work.

## Signatures

Licensor: ____________________  Date: __________

Licensee: ____________________  Date: __________

## Required legal review before use

- Confirm that the signing Licensor owns or controls every right being licensed.
- Review the existing public PolyForm Noncommercial license and the version-specific permission.
- Confirm governing law, venue, privacy/data-processing rules, export and sanctions considerations, tax treatment, payment mechanics, and enforceability.
- Adapt liability, indemnity, security incident, confidentiality, and termination terms to the pilot risk.
