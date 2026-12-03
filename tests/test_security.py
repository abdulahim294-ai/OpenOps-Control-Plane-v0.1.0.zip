import tempfile
import unittest

from fastapi.testclient import TestClient

from openops.api.app import create_app
from openops.domain import ActionRequest
from openops.security.auth import AuthorizationError, Principal, authorize
from openops.service import OpenOps
from openops.storage.sqlite import Store


class FakeVerifier:
    def verify(self, token):
        if token == "operator-a":
            return Principal("user-a", "tenant-a", frozenset({"operator", "viewer"}))
        if token == "approver-a":
            return Principal("approver-a", "tenant-a", frozenset({"approver", "viewer"}))
        if token == "viewer-b":
            return Principal("user-b", "tenant-b", frozenset({"viewer"}))
        raise ValueError("invalid token")


class SecurityTests(unittest.TestCase):
    def setUp(self):
        self.store = Store(tempfile.mktemp(suffix=".db"))
        self.service = OpenOps(self.store)
        self.client = TestClient(create_app(service=self.service, verifier=FakeVerifier()))

    def test_role_check_is_default_deny(self):
        principal = Principal("reader", "tenant-a", frozenset({"viewer"}))
        with self.assertRaises(AuthorizationError):
            authorize(principal, {"approver"})

    def test_console_requires_oidc_public_client_configuration(self):
        response = self.client.get("/console")
        self.assertEqual(response.status_code, 503)

    def test_security_headers_keep_console_script_policy(self):
        response = self.client.get("/health")
        self.assertIn("script-src 'self' 'unsafe-inline'", response.headers["content-security-policy"])
        self.assertIn("frame-ancestors 'none'", response.headers["content-security-policy"])

    def test_missing_bearer_is_rejected(self):
        response = self.client.get("/runs")
        self.assertEqual(response.status_code, 401)

    def test_operator_can_create_with_idempotency(self):
        response = self.client.post(
            "/runs",
            headers={"Authorization": "Bearer operator-a", "Idempotency-Key": "security-test-001"},
            json={"action": "record-event", "payload": {"event": "test"}},
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()["tenant_id"], "tenant-a")

    def test_viewer_cannot_approve(self):
        response = self.client.post(
            "/runs/not-real/approve",
            headers={"Authorization": "Bearer viewer-b"},
        )
        self.assertEqual(response.status_code, 403)

    def test_tenant_data_isolation(self):
        first = self.service.create(ActionRequest(
            "record-event", {"event": "private-a"}, actor="a",
            idempotency_key="tenant-a-key", tenant_id="tenant-a",
        ))[0]
        self.assertIsNotNone(self.store.get(first["id"], "tenant-a"))
        self.assertIsNone(self.store.get(first["id"], "tenant-b"))
        self.assertEqual(self.store.list("tenant-b"), [])

    def test_request_owner_cannot_approve_own_execution(self):
        execution = self.service.create(ActionRequest(
            "send-notification", {}, actor="requester", environment="production",
            idempotency_key="self-approval-test",
        ))[0]
        with self.assertRaisesRegex(ValueError, "cannot approve their own"):
            self.service.approve(execution["id"], "requester", "default")
        self.assertEqual(self.store.get(execution["id"])["state"], "AWAITING_APPROVAL")
        events = [item["event"] for item in self.store.audits(execution["id"])]
        self.assertIn("SELF_APPROVAL_DENIED", events)

    def test_secret_fields_are_redacted_from_execution_responses(self):
        response = self.client.post(
            "/runs",
            headers={"Authorization": "Bearer operator-a", "Idempotency-Key": "redaction-test-001"},
            json={
                "action": "record-event",
                "payload": {
                    "event": "safe",
                    "api_key": "should-not-leak",
                    "nested": {"refresh_token": "also-secret"},
                    "notes": "Authorization: Bearer abc.def.ghi",
                },
            },
        )
        self.assertEqual(response.status_code, 201)
        self.assertNotIn("should-not-leak", response.text)
        self.assertNotIn("also-secret", response.text)
        self.assertNotIn("abc.def.ghi", response.text)
        self.assertIn("[REDACTED]", response.text)

    def test_unconfigured_webhook_is_rejected_before_run_is_saved(self):
        response = self.client.post(
            "/runs",
            headers={"Authorization": "Bearer operator-a", "Idempotency-Key": "webhook-unset-001"},
            json={
                "action": "webhook-dispatch",
                "payload": {"connector_id": "missing", "data": {"x": 1}},
            },
        )
        self.assertEqual(response.status_code, 422)
        self.assertEqual(self.store.list("tenant-a"), [])

    def test_destructive_request_requires_approval_even_in_development(self):
        execution = self.service.create(ActionRequest(
            "record-event", {"event": "would-delete", "destructive": True},
            actor="operator", environment="development",
            idempotency_key="destructive-approval-test",
        ))[0]
        self.assertEqual(execution["state"], "AWAITING_APPROVAL")
        self.assertTrue(execution["plan"]["approval_required"])
        self.assertIn("RISK_ESCALATED_TO_APPROVAL", [
            item["event"] for item in self.store.audits(execution["id"])
        ])


if __name__ == "__main__":
    unittest.main()
