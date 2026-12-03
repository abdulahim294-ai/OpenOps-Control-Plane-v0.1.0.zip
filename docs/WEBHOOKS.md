# Signed webhook integration

NabadGate delivers approved actions to a fixed HTTPS connector configured by the operator. It never accepts a target URL from an untrusted automation payload.

## 1. Configure a connector

Example environment variables:

~~~bash
OPENOPS_WEBHOOK_CONNECTORS_JSON='{"n8n-main":{"url":"https://automation.example.com/webhook/nabadgate-approved","secret_env":"NABADGATE_N8N_WEBHOOK_SECRET","allowed_tenants":["tenant-demo"],"timeout_seconds":8}}'
NABADGATE_N8N_WEBHOOK_SECRET='GENERATE_A_RANDOM_SECRET_AT_LEAST_32_BYTES'
~~~

allowed_tenants is mandatory and must list exact tenant IDs. Use a different secret for each connector. Inject secrets from your deployment secret manager in production.

## 2. Submit a gated action

~~~http
POST /runs
Authorization: Bearer <operator-token>
Idempotency-Key: workflow-activity-1001
Content-Type: application/json

{
  "action": "webhook-dispatch",
  "environment": "development",
  "source": "n8n",
  "payload": {
    "connector_id": "n8n-main",
    "data": {
      "ticket_id": "T-100",
      "operation": "close-ticket"
    }
  }
}
~~~

webhook-dispatch always enters AWAITING_APPROVAL, even in development. An approver must have the approver role and must not be the request owner.

## 3. Verify the signature at the receiver

NabadGate sends these headers:

- X-NabadGate-Timestamp: Unix timestamp in seconds.
- X-NabadGate-Signature: sha256=<hex HMAC>.
- X-NabadGate-Execution-ID: immutable execution ID.
- Idempotency-Key: same execution ID.

The signature is HMAC-SHA256(secret, timestamp + "." + raw_request_body).

Example FastAPI receiver. This sample keeps the idempotency set in memory only; replace it with a durable database table with a unique constraint before using it for real side effects.

~~~python
import hashlib
import hmac
import json
import os
import time

from fastapi import FastAPI, HTTPException, Request

app = FastAPI()
SECRET = os.environ["NABADGATE_N8N_WEBHOOK_SECRET"]
_seen = set()


@app.post("/webhook/nabadgate-approved")
async def receive(request: Request):
    raw = await request.body()
    timestamp = request.headers.get("X-NabadGate-Timestamp", "")
    signature = request.headers.get("X-NabadGate-Signature", "")
    key = request.headers.get("Idempotency-Key", "")

    try:
        issued_at = int(timestamp)
    except ValueError:
        raise HTTPException(401, "invalid signature timestamp")

    if abs(int(time.time()) - issued_at) > 300:
        raise HTTPException(401, "signature timestamp expired")

    expected = hmac.new(
        SECRET.encode("utf-8"),
        timestamp.encode("ascii") + b"." + raw,
        hashlib.sha256,
    ).hexdigest()

    if not hmac.compare_digest(signature, "sha256=" + expected):
        raise HTTPException(401, "invalid signature")

    if not key:
        raise HTTPException(400, "missing idempotency key")

    if key in _seen:
        return {"status": "duplicate", "idempotency_key": key}

    event = json.loads(raw)
    # In production: atomically insert key into a durable table with a UNIQUE
    # constraint before calling the downstream system.
    _seen.add(key)
    # Perform the allowlisted business operation here.
    return {"status": "accepted", "event": event["event"], "idempotency_key": key}
~~~

## 4. Network and delivery protections

The adapter requires HTTPS on the default port, rejects userinfo/query/fragment and local hostnames, resolves the configured host and rejects non-public IPs, pins the chosen public IP while keeping TLS hostname verification, follows no redirects, enforces an 8-second default timeout (2–30 seconds configurable), limits request and response sizes, and signs the exact raw JSON bytes.

These controls reduce SSRF risk but do not replace network egress policy. Configure outbound firewall rules to permit only the identity provider and approved connector destinations. The adapter has no proxy support in this release.

## 5. Recovery after a process interruption

The record is persisted as EXECUTING before the outbound call. If the process terminates while delivering, it may remain EXECUTING. After OPENOPS_EXECUTION_STALE_SECONDS (default 90 seconds), an operator can mark it timed out:

~~~http
POST /runs/<execution-id>/recover
Authorization: Bearer <operator-token>
~~~

Then retry:

~~~http
POST /runs/<execution-id>/retry
Authorization: Bearer <operator-token>
~~~

A retry may send the same event again. The receiver must enforce a durable unique constraint on Idempotency-Key and deduplicate before applying side effects. NabadGate does not promise exactly-once semantics for external systems.

## n8n integration boundary

Use n8n's HTTP Request node to submit the action to NabadGate, then configure an n8n Webhook node at the fixed receiver URL. Verify the HMAC and timestamp before connecting the event to any action that changes data. This release provides a standard signed webhook contract; it does not include a native n8n node or a prebuilt import-ready workflow.
