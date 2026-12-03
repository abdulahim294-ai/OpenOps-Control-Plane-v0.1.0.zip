import os
import tempfile
import unittest
from unittest.mock import patch

from openops.cli.main import _store
from openops.storage.sqlite import Store


class CliStorageTests(unittest.TestCase):
    def test_production_refuses_sqlite_fallback(self):
        with patch.dict(os.environ, {"OPENOPS_ENV": "production"}, clear=True):
            with self.assertRaisesRegex(RuntimeError, "refusing SQLite fallback"):
                _store()

    def test_development_can_use_local_sqlite(self):
        with tempfile.TemporaryDirectory() as directory:
            path = os.path.join(directory, "local.db")
            with patch.dict(os.environ, {"OPENOPS_ENV": "development", "OPENOPS_DB": path}, clear=True):
                store = _store()
            self.assertIsInstance(store, Store)
            self.assertTrue(store.healthcheck())


if __name__ == "__main__":
    unittest.main()
