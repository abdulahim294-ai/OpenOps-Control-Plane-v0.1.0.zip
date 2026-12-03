import tempfile
import unittest
from datetime import datetime, timedelta, timezone

from openops.domain import ActionRequest
from openops.service import OpenOps
from openops.storage.sqlite import Store


class ExecutionRecoveryTests(unittest.TestCase):
    def setUp(self):
        self.store = Store(tempfile.mktemp(suffix=".db"))
        self.service = OpenOps(self.store)

    def test_stale_execution_can_be_marked_timed_out_and_retried(self):
        execution = self.service.create(ActionRequest(
            "send-notification",
            {},
            actor="requester",
            environment="production",
            idempotency_key="recovery-test-001",
        ))[0]
        execution["state"] = "EXECUTING"
        execution["attempt_started_at"] = (datetime.now(timezone.utc) - timedelta(minutes=5)).isoformat()
        self.store.update(execution)

        timed_out = self.service.recover_stale(
            execution["id"], "operator", tenant_id="default", min_age_seconds=30
        )
        self.assertEqual(timed_out["state"], "TIMED_OUT")
        retried = self.service.retry(execution["id"], "operator", "default")
        self.assertEqual(retried["state"], "SUCCEEDED")
        self.assertEqual(retried["attempt_count"], 1)

    def test_recent_execution_cannot_be_recovered_early(self):
        execution = self.service.create(ActionRequest(
            "send-notification",
            {},
            actor="requester",
            environment="production",
            idempotency_key="recovery-test-002",
        ))[0]
        execution["state"] = "EXECUTING"
        execution["attempt_started_at"] = datetime.now(timezone.utc).isoformat()
        self.store.update(execution)
        with self.assertRaisesRegex(ValueError, "not stale"):
            self.service.recover_stale(
                execution["id"], "operator", tenant_id="default", min_age_seconds=30
            )


if __name__ == "__main__":
    unittest.main()
