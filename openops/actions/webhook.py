"""Allowlisted, signed HTTPS webhook adapter.

Targets are provisioned by the deployment operator, never supplied by an automation
payload. Each connector has a tenant allowlist and a secret stored in the environment.
"""
import hashlib
import hmac
import http.client
import ipaddress
import json
import os
import re
import socket
import ssl
import time
from urllib.parse import urlsplit

from .base import Action


_CONNECTOR_ID = re.compile(r"^[a-z0-9][a-z0-9_-]{1,63}$")
_RESERVED_KEYS = {"_openops_execution_id", "_openops_tenant_id"}


class WebhookConfigurationError(ValueError):
    pass


class _PinnedHTTPSConnection(http.client.HTTPSConnection):
    """HTTPS connection pinned to a previously validated public DNS address."""

    def __init__(self, hostname, ip_address, timeout):
        super().__init__(hostname, port=443, timeout=timeout, context=ssl.create_default_context())
        self._pinned_ip = ip_address

    def connect(self):
        raw = socket.create_connection((self._pinned_ip, 443), self.timeout)
        try:
            self.sock = self._context.wrap_socket(raw, server_hostname=self.host)
        except Exception:
            raw.close()
            raise


def _load_connectors():
    raw = os.getenv("OPENOPS_WEBHOOK_CONNECTORS_JSON", "{}")
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise WebhookConfigurationError("webhook connector configuration is invalid JSON") from exc
    if not isinstance(parsed, dict):
        raise WebhookConfigurationError("webhook connector configuration must be an object")

    connectors = {}
    for connector_id, config in parsed.items():
        if not isinstance(connector_id, str) or not _CONNECTOR_ID.fullmatch(connector_id):
            raise WebhookConfigurationError("webhook connector ID has an invalid format")
        if not isinstance(config, dict):
            raise WebhookConfigurationError(f"connector {connector_id} must be an object")
        if set(config) - {"url", "secret_env", "allowed_tenants", "timeout_seconds"}:
            raise WebhookConfigurationError(f"connector {connector_id} contains unsupported settings")

        url = config.get("url")
        secret_env = config.get("secret_env")
        tenants = config.get("allowed_tenants")
        timeout = config.get("timeout_seconds", 8)

        if not isinstance(url, str) or not isinstance(secret_env, str) or not secret_env:
            raise WebhookConfigurationError(f"connector {connector_id} needs a URL and secret_env")
        if not isinstance(tenants, list) or not tenants or not all(
            isinstance(item, str) and item.strip() for item in tenants
        ):
            raise WebhookConfigurationError(f"connector {connector_id} needs a non-empty allowed_tenants list")
        if isinstance(timeout, bool) or not isinstance(timeout, (int, float)) or not 2 <= timeout <= 30:
            raise WebhookConfigurationError(f"connector {connector_id} timeout must be between 2 and 30 seconds")

        parts = urlsplit(url)
        hostname = (parts.hostname or "").rstrip(".").lower()
        if (
            parts.scheme != "https"
            or not hostname
            or parts.username is not None
            or parts.password is not None
            or parts.port not in (None, 443)
            or parts.query
            or parts.fragment
            or hostname == "localhost"
            or hostname.endswith((".localhost", ".local", ".internal", ".test", ".invalid"))
        ):
            raise WebhookConfigurationError(
                f"connector {connector_id} must use a fixed HTTPS URL on the default port without credentials, query, or fragment"
            )
        try:
            hostname.encode("ascii")
        except UnicodeEncodeError as exc:
            raise WebhookConfigurationError(f"connector {connector_id} hostname must be ASCII/IDNA") from exc

        connectors[connector_id] = {
            "url": url,
            "hostname": hostname,
            "path": parts.path or "/",
            "secret_env": secret_env,
            "allowed_tenants": frozenset(tenants),
            "timeout_seconds": float(timeout),
        }
    return connectors


def _resolve_public_ip(hostname):
    try:
        records = socket.getaddrinfo(hostname, 443, type=socket.SOCK_STREAM)
    except OSError as exc:
        raise RuntimeError("webhook connector hostname could not be resolved") from exc

    addresses = []
    for record in records:
        address = record[4][0]
        try:
            parsed = ipaddress.ip_address(address)
        except ValueError as exc:
            raise RuntimeError("webhook connector resolved to an invalid IP address") from exc
        if not parsed.is_global:
            raise RuntimeError("webhook connector resolved to a non-public IP address")
        if address not in addresses:
            addresses.append(address)
    if not addresses:
        raise RuntimeError("webhook connector has no public IP address")
    return addresses[0]


class WebhookDispatch(Action):
    name = "webhook-dispatch"
    rollback_supported = False
    max_payload_bytes = 256 * 1024
    max_response_bytes = 8192

    def __init__(self):
        self.connectors = _load_connectors()

    def _connector(self, payload):
        connector_id = payload.get("connector_id")
        if not isinstance(connector_id, str) or not _CONNECTOR_ID.fullmatch(connector_id):
            raise ValueError("connector_id is required and must be a valid configured connector ID")
        connector = self.connectors.get(connector_id)
        if connector is None:
            raise ValueError("webhook connector is not configured")
        return connector_id, connector

    def validate(self, payload):
        if not isinstance(payload, dict):
            raise ValueError("webhook payload must be an object")
        connector_id, connector = self._connector(payload)
        data = payload.get("data")
        if not isinstance(data, dict):
            raise ValueError("webhook data must be a JSON object")
        if _RESERVED_KEYS.intersection(data):
            raise ValueError("webhook data contains reserved context keys")
        try:
            encoded = json.dumps(data, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode("utf-8")
        except (TypeError, ValueError) as exc:
            raise ValueError("webhook data must contain valid JSON values") from exc
        if len(encoded) > self.max_payload_bytes:
            raise ValueError("webhook data exceeds the 256 KiB connector limit")
        return connector_id

    def plan(self, payload):
        connector_id, connector = self._connector(payload)
        return {
            "action": self.name,
            "target": connector_id,
            "rollback_supported": False,
            "approval_required": True,
            "side_effects": ["send one signed HTTPS POST to an operator-configured connector"],
        }

    def execute(self, payload):
        connector_id = self.validate(payload)
        connector = self.connectors[connector_id]
        tenant_id = payload.get("_openops_tenant_id")
        execution_id = payload.get("_openops_execution_id")
        if not isinstance(tenant_id, str) or tenant_id not in connector["allowed_tenants"]:
            raise PermissionError("tenant is not authorized to use this webhook connector")
        if not isinstance(execution_id, str) or not execution_id:
            raise ValueError("execution context is missing")

        secret = os.getenv(connector["secret_env"], "")
        if len(secret.encode("utf-8")) < 32:
            raise RuntimeError("webhook connector secret is missing or too short")

        envelope = {
            "event": "amanahops.approved_action",
            "execution_id": execution_id,
            "tenant_id": tenant_id,
            "data": payload["data"],
        }
        body = json.dumps(
            envelope, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False
        ).encode("utf-8")
        if len(body) > self.max_payload_bytes:
            raise ValueError("signed webhook envelope exceeds the 256 KiB connector limit")

        timestamp = str(int(time.time()))
        signing_input = timestamp.encode("ascii") + b"." + body
        digest = hmac.new(secret.encode("utf-8"), signing_input, hashlib.sha256).hexdigest()
        ip_address = _resolve_public_ip(connector["hostname"])
        connection = _PinnedHTTPSConnection(
            connector["hostname"], ip_address, connector["timeout_seconds"]
        )
        try:
            connection.request(
                "POST",
                connector["path"],
                body=body,
                headers={
                    "Content-Type": "application/json",
                    "Accept": "application/json",
                    "User-Agent": "AmanahOps-Webhook/0.3",
                    "X-AmanahOps-Timestamp": timestamp,
                    "X-AmanahOps-Signature": f"sha256={digest}",
                    "X-AmanahOps-Execution-ID": execution_id,
                    "Idempotency-Key": execution_id,
                },
            )
            response = connection.getresponse()
            # Read a bounded response to avoid an untrusted connector exhausting memory.
            response.read(self.max_response_bytes + 1)
            if not 200 <= response.status < 300:
                raise RuntimeError(f"webhook connector returned HTTP {response.status}")
            return {
                "status": "delivered",
                "connector_id": connector_id,
                "http_status": response.status,
                "idempotency_key": execution_id,
            }
        finally:
            connection.close()
