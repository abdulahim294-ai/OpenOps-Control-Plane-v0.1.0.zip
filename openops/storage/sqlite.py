import json
import sqlite3
import threading
from contextlib import contextmanager
from pathlib import Path


class Store:
    """Local development store. Use PostgresStore for multi-process deployments."""

    def __init__(self, path="openops.db"):
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(path, check_same_thread=False, timeout=30)
        self.db.row_factory = sqlite3.Row
        self.lock = threading.RLock()
        self.init()

    def init(self):
        with self.lock, self.db:
            self.db.execute("PRAGMA foreign_keys=ON")
            self.db.execute("PRAGMA journal_mode=WAL")
            self.db.executescript(
                "CREATE TABLE IF NOT EXISTS executions("
                "id TEXT PRIMARY KEY, idempotency_key TEXT UNIQUE, data TEXT NOT NULL);"
                "CREATE TABLE IF NOT EXISTS audit("
                "id INTEGER PRIMARY KEY AUTOINCREMENT, execution_id TEXT, event TEXT, "
                "actor TEXT, timestamp TEXT, metadata TEXT);"
            )

    @contextmanager
    def execution_lock(self, execution_id):
        # Serializes mutations inside this local Python process only.
        with self.lock:
            yield

    def healthcheck(self):
        with self.lock:
            self.db.execute("SELECT 1").fetchone()
        return True

    @staticmethod
    def _tenant_matches(data, tenant_id):
        return tenant_id is None or data.get("tenant_id", "default") == tenant_id

    def get_by_key(self, key, tenant_id=None):
        if not key:
            return None
        with self.lock:
            row = self.db.execute(
                "SELECT data FROM executions WHERE idempotency_key=?", (key,)
            ).fetchone()
            if not row:
                return None
            data = json.loads(row["data"])
            return data if self._tenant_matches(data, tenant_id) else None

    def save(self, execution):
        with self.lock, self.db:
            self.db.execute(
                "INSERT INTO executions(id,idempotency_key,data) VALUES(?,?,?)",
                (execution["id"], execution.get("idempotency_key"), json.dumps(execution)),
            )

    def update(self, execution):
        with self.lock, self.db:
            self.db.execute(
                "UPDATE executions SET data=? WHERE id=?",
                (json.dumps(execution), execution["id"]),
            )

    def get(self, execution_id, tenant_id=None):
        with self.lock:
            row = self.db.execute(
                "SELECT data FROM executions WHERE id=?", (execution_id,)
            ).fetchone()
            if not row:
                return None
            data = json.loads(row["data"])
            return data if self._tenant_matches(data, tenant_id) else None

    def list(self, tenant_id=None):
        with self.lock:
            values = [
                json.loads(row["data"])
                for row in self.db.execute("SELECT data FROM executions ORDER BY rowid DESC")
            ]
            return [item for item in values if self._tenant_matches(item, tenant_id)]

    def audit(self, execution_id, event, actor, timestamp, metadata):
        with self.lock, self.db:
            self.db.execute(
                "INSERT INTO audit(execution_id,event,actor,timestamp,metadata) VALUES(?,?,?,?,?)",
                (execution_id, event, actor, timestamp, json.dumps(metadata)),
            )

    def audits(self, execution_id, tenant_id=None):
        if tenant_id is not None and not self.get(execution_id, tenant_id):
            return []
        with self.lock:
            return [
                dict(row)
                for row in self.db.execute(
                    "SELECT * FROM audit WHERE execution_id=? ORDER BY id", (execution_id,)
                )
            ]
