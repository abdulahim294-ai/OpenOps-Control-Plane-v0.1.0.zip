import os
import unittest
from concurrent.futures import ThreadPoolExecutor

from openops.storage.postgres import PostgresStore


DATABASE_URL = os.getenv("OPENOPS_TEST_DATABASE_URL")


@unittest.skipUnless(DATABASE_URL, "PostgreSQL integration URL not configured")
class PostgresStoreTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.store = PostgresStore(DATABASE_URL)

    @classmethod
    def tearDownClass(cls):
        cls.store.close()

    def test_tenant_scoped_idempotency(self):
        import uuid
        key = uuid.uuid4().hex
        first = {
            "id": str(uuid.uuid4()), "tenant_id": "tenant-one",
            "idempotency_key": key, "state": "RECEIVED", "created_at": "2026-01-01T00:00:00+00:00",
        }
        second = {
            "id": str(uuid.uuid4()), "tenant_id": "tenant-two",
            "idempotency_key": key, "state": "RECEIVED", "created_at": "2026-01-01T00:00:00+00:00",
        }
        self.store.save(first)
        self.store.save(second)
        self.assertEqual(self.store.get_by_key(key, "tenant-one")["id"], first["id"])
        self.assertEqual(self.store.get_by_key(key, "tenant-two")["id"], second["id"])

    def test_audit_hash_chain_verifies(self):
        import uuid
        execution_id = str(uuid.uuid4())
        record = {
            "id": execution_id, "tenant_id": "audit-tenant",
            "idempotency_key": None, "state": "RECEIVED", "created_at": "2026-01-01T00:00:00+00:00",
        }
        self.store.save(record)
        from datetime import datetime, timezone
        self.store.audit(execution_id, "CREATED", "test", datetime.now(timezone.utc).isoformat(), {"ok": True})
        self.store.audit(execution_id, "CHECKED", "test", datetime.now(timezone.utc).isoformat(), {"count": 2})
        self.assertTrue(self.store.verify_audit_chain(execution_id, "audit-tenant"))

    def test_advisory_lock_serializes_workers(self):
        import uuid
        execution_id = str(uuid.uuid4())
        record = {
            "id": execution_id, "tenant_id": "lock-tenant",
            "idempotency_key": None, "state": "RECEIVED", "created_at": "2026-01-01T00:00:00+00:00",
        }
        self.store.save(record)

        def locked_append(worker):
            from datetime import datetime, timezone
            with self.store.execution_lock(execution_id):
                self.store.audit(
                    execution_id, "LOCKED", "worker",
                    datetime.now(timezone.utc).isoformat(), {"worker": worker},
                )

        with ThreadPoolExecutor(max_workers=8) as pool:
            list(pool.map(locked_append, range(16)))
        rows = self.store.audits(execution_id, "lock-tenant")
        self.assertEqual(len(rows), 16)
        self.assertEqual([row["sequence_no"] for row in rows], list(range(1, 17)))
        self.assertTrue(self.store.verify_audit_chain(execution_id, "lock-tenant"))


if __name__ == "__main__":
    unittest.main()
