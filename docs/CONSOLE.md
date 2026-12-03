# NabadGate browser console

The console is served from the same origin as the API at /console. It is a lightweight operational interface for reviewing executions and approvals, not a full multi-tenant administration or billing portal.

## Identity-provider setup

Register a public Single Page Application client in the OIDC provider. Configure Authorization Code with PKCE (S256). Do not create a browser client secret and do not expose a confidential client secret to the console.

Set these environment variables:

~~~bash
OPENOPS_OIDC_AUTHORIZATION_ENDPOINT=https://identity.example.com/authorize
OPENOPS_OIDC_TOKEN_ENDPOINT=https://identity.example.com/oauth/token
OPENOPS_OIDC_CLIENT_ID=YOUR_PUBLIC_SPA_CLIENT_ID
OPENOPS_OIDC_REDIRECT_URI=https://nabadgate.example.com/console
OPENOPS_OIDC_SCOPE=openid profile email
OPENOPS_OIDC_AUDIENCE=nabadgate-api
~~~

Register the exact redirect URI, including path, in the identity provider. Add the console origin to the provider's allowed web origins and allow browser CORS for the token endpoint. The provider must issue an API access token with the expected issuer, audience, subject, tenant_id and roles claims. Map the operator, approver, viewer and admin roles in the provider; role claims must not come from user-editable profile fields.

Use localhost redirect URIs only for local development. Production must use HTTPS.

## Session behavior

The console uses OAuth state and PKCE. The PKCE verifier and state are held in tab-scoped sessionStorage during the authorization redirect. The access token remains in page memory only and is not written to localStorage or sessionStorage. Reloading the page requires signing in again. Signing out clears the in-memory access token; the user may still need to sign out at the identity provider to end its SSO session.

The console does not use an ID token for API authorization. The API independently validates the access-token signature and claims on each protected request.

## Operations

- Operators can create requests, run dry-runs, inspect executions, cancel eligible runs, recover stale runs, and retry failed/timed-out runs.
- Approvers can approve or reject pending executions. The API rejects self-approval.
- Viewers can inspect executions and audit events but cannot mutate them.
- Administrators pass the API role gate, but this release does not include organization/user management.

The API remains the authority for permissions and tenant isolation. Hiding a button in the browser is never a security control.
