import hashlib
import hmac
import json
import os
import unittest
from unittest.mock import patch

from openops.actions.webhook import WebhookDispatch, WebhookConfigurationError


class FakeResponse:
    status = 202

    def read(self, limit):
        return b'{"accepted":true}'


class FakeConnection:
    last_request = None
    last_instance = None

    def __init__(self, host, ip_address, timeout):
        self.host = host
        self.ip_address = ip_address
        self.timeout = timeout
        self.closed = False
        FakeConnection.last_instance = self

    def request(self, method, path, body, headers):
        FakeConnection.last_request = {
            "method": method,
            "path": path,
            "body": body,
            "headers": headers,
        }

    def getresponse(self):
        return FakeResponse()

    def close(self):
        self.closed = True


class WebhookTests(unittest.TestCase):
    def setUp(self):
        FakeConnection.last_request = None
        FakeConnection.last_instance = None
        self.env = {
            "OPENOPS_WEBHOOK_CONNECTORS_JSON": json.dumps({
                "n8n-main": {
                    "url": "https://hooks.example.com/webhook/nabadgate",
                    "secret_env": "NABADGATE_TEST_HOOK_SECRET",
                    "allowed_tenants": ["tenant-a"],
                    "timeout_seconds": 5,
                }
            }),
            "NABADGATE_TEST_HOOK_SECRET": "test-secret-at-least-thirty-two-bytes-long",
        }

    def test_signed_delivery_uses_operator_configured_target_and_stable_key(self):
        with patch.dict(os.environ, self.env, clear=False):
            with patch("openops.actions.webhook._resolve_public_ip", return_value="93.184.216.34"):
                with patch("openops.actions.webhook._PinnedHTTPSConnection", FakeConnection):
                    action = WebhookDispatch()
                    result = action.execute({
                        "connector_id": "n8n-main",
                        "data": {"record_id": "R-100", "approved": True},
                        "_openops_execution_id": "exec-123",
                        "_openops_tenant_id": "tenant-a",
                    })

        request = FakeConnection.last_request
        self.assertEqual(result["status"], "delivered")
        self.assertEqual(request["method"], "POST")
        self.assertEqual(request["path"], "/webhook/nabadgate")
        self.assertEqual(request["headers"]["Idempotency-Key"], "exec-123")
        timestamp = request["headers"]["X-NabadGate-Timestamp"]
        expected = hmac.new(
            self.env["NABADGATE_TEST_HOOK_SECRET"].encode(),
            timestamp.encode() + b"." + request["body"],
            hashlib.sha256,
        ).hexdigest()
        self.assertEqual(request["headers"]["X-NabadGate-Signature"], "sha256=" + expected)
        self.assertTrue(FakeConnection.last_instance.closed)

    def test_tenant_not_in_connector_allowlist_is_denied(self):
        with patch.dict(os.environ, self.env, clear=False):
            action = WebhookDispatch()
        with self.assertRaises(PermissionError):
            action.execute({
                "connector_id": "n8n-main",
                "data": {"record_id": "R-100"},
                "_openops_execution_id": "exec-123",
                "_openops_tenant_id": "tenant-b",
            })

    def test_private_dns_address_is_rejected(self):
        with patch.dict(os.environ, self.env, clear=False):
            with patch(
                "openops.actions.webhook.socket.getaddrinfo",
                return_value=[(2, 1, 6, "", ("127.0.0.1", 443))],
            ):
                with patch("openops.actions.webhook._PinnedHTTPSConnection", FakeConnection):
                    action = WebhookDispatch()
                    with self.assertRaises(RuntimeError):
                        action.execute({
                            "connector_id": "n8n-main",
                            "data": {"record_id": "R-100"},
                            "_openops_execution_id": "exec-123",
                            "_openops_tenant_id": "tenant-a",
                        })
        self.assertIsNone(FakeConnection.last_request)

    def test_http_connector_target_is_rejected(self):
        config = json.dumps({
            "bad-target": {
                "url": "http://hooks.example.com/webhook/nabadgate",
                "secret_env": "NABADGATE_TEST_HOOK_SECRET",
                "allowed_tenants": ["tenant-a"],
            }
        })
        with patch.dict(os.environ, {
            "OPENOPS_WEBHOOK_CONNECTORS_JSON": config,
            "NABADGATE_TEST_HOOK_SECRET": self.env["NABADGATE_TEST_HOOK_SECRET"],
        }, clear=False):
            with self.assertRaises(WebhookConfigurationError):
                WebhookDispatch()


if __name__ == "__main__":
    unittest.main()
