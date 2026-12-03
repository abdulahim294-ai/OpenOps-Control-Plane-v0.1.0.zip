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


if __name__ == "__main__":
    unittest.main()
