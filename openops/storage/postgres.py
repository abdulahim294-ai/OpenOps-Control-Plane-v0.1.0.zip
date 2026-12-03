"""PostgreSQL storage with tenant-scoped idempotency and transaction-level locks."""
import hashlib
import json
import threading
from contextlib import contextmanager

from sqlalchemy import create_engine, text


class PostgresStore:
    def __init__(self, database_url, *, pool_size=10, max_overflow=20):
        if not database_url or not database_url.startswith(("postgresql://", "postgresql+psycopg://")):
            raise ValueError("OPENOPS_DATABASE_URL must be a PostgreSQL URL")
        self.engine = create_engine(
            database_url,
            pool_pre_ping=True,
            pool_size=pool_size,
            max_overflow=max_overflow,
            pool_timeout=30,
            pool_recycle=1800,
            future=True,
        )
        self._local = threading.local()
        self.init()

    @contextmanager
    def _connection(self, write=False):
        active = getattr(self._local, "connection", None)
        if active is not None:
            yield active
            return
        manager = self.engine.begin() if write else self.engine.connect()
        with manager as connection:
            yield connection

    def init(self):
        statements = [
            """
            CREATE TABLE IF NOT EXISTS openops_executions (
                id TEXT PRIMARY KEY,
                tenant_id TEXT NOT NULL,
                idempotency_key TEXT,
                data JSONB NOT NULL,
                created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
                updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
            )
            """,
            """
            CREATE UNIQUE INDEX IF NOT EXISTS uq_openops_tenant_idempotency
            ON openops_executions (tenant_id, idempotency_key)
            WHERE idempotency_key IS NOT NULL
            """,
            """
            CREATE INDEX IF NOT EXISTS ix_openops_executions_tenant_created
            ON openops_executions (tenant_id, created_at DESC)
            """,
            """
            CREATE TABLE IF NOT EXISTS openops_audit (
                id BIGSERIAL PRIMARY KEY,
                execution_id TEXT NOT NULL REFERENCES openops_executions(id),
                tenant_id TEXT NOT NULL,
                sequence_no BIGINT NOT NULL,
                event TEXT NOT NULL,
                actor TEXT NOT NULL,
                timestamp TIMESTAMPTZ NOT NULL,
                metadata JSONB NOT NULL,
                previous_hash TEXT NOT NULL,
                event_hash TEXT NOT NULL,
                UNIQUE (execution_id, sequence_no)
            )
            """,
            "CREATE INDEX IF NOT EXISTS ix_openops_audit_tenant_execution ON openops_audit (tenant_id, execution_id, sequence_no)",
        ]
        with self.engine.begin() as connection:
            for statement in statements:
                connection.execute(text(statement))

    @contextmanager
    def execution_lock(self, execution_id):
        active = getattr(self._local, "connection", None)
        if active is not None:
            active.execute(
                text("SELECT pg_advisory_xact_lock(hashtextextended(:lock_key, 0))"),
                {"lock_key": execution_id},
            )
            yield
            return
        with self.engine.begin() as connection:
            self._local.connection = connection
            try:
                connection.execute(
                    text("SELECT pg_advisory_xact_lock(hashtextextended(:lock_key, 0))"),
                    {"lock_key": execution_id},
                )
                yield
            finally:
                del self._local.connection

    def healthcheck(self):
        with self._connection() as connection:
            connection.execute(text("SELECT 1"))
        return True

    @staticmethod
    def _decode(value):
        return json.loads(value) if isinstance(value, str) else value

    def get_by_key(self, key, tenant_id="default"):
        if not key:
            return None
        with self._connection() as connection:
            row = connection.execute(
                text("SELECT data FROM openops_executions WHERE tenant_id=:tenant AND idempotency_key=:key"),
                {"tenant": tenant_id or "default", "key": key},
            ).mappings().first()
            return self._decode(row["data"]) if row else None

    def save(self, execution):
        with self._connection(write=True) as connection:
            connection.execute(
                text("""
                    INSERT INTO openops_executions(id, tenant_id, idempotency_key, data)
                    VALUES (:id, :tenant, :key, CAST(:data AS JSONB))
                """),
                {
                    "id": execution["id"],
                    "tenant": execution.get("tenant_id", "default"),
                    "key": execution.get("idempotency_key"),
                    "data": json.dumps(execution, separators=(",", ":")),
                },
            )

    def update(self, execution):
        with self._connection(write=True) as connection:
            connection.execute(
                text("""
                    UPDATE openops_executions
                    SET data=CAST(:data AS JSONB), updated_at=now()
                    WHERE id=:id AND tenant_id=:tenant
                """),
                {
                    "data": json.dumps(execution, separators=(",", ":")),
                    "id": execution["id"],
                    "tenant": execution.get("tenant_id", "default"),
                },
            )

    def get(self, execution_id, tenant_id=None):
        query = "SELECT data FROM openops_executions WHERE id=:id"
        params = {"id": execution_id}
        if tenant_id is not None:
            query += " AND tenant_id=:tenant"
            params["tenant"] = tenant_id
        with self._connection() as connection:
            row = connection.execute(text(query), params).mappings().first()
            return self._decode(row["data"]) if row else None

    def list(self, tenant_id=None):
        query = "SELECT data FROM openops_executions"
        params = {}
        if tenant_id is not None:
            query += " WHERE tenant_id=:tenant"
            params["tenant"] = tenant_id
        query += " ORDER BY created_at DESC LIMIT 1000"
        with self._connection() as connection:
            return [self._decode(row["data"]) for row in connection.execute(text(query), params).mappings()]

    def audit(self, execution_id, event, actor, timestamp, metadata):
        # Every event append is serialized per execution, even when called outside a service lock.
        if getattr(self._local, "connection", None) is None:
            with self.execution_lock(execution_id):
                return self.audit(execution_id, event, actor, timestamp, metadata)
        with self._connection(write=True) as connection:
            execution = connection.execute(
                text("SELECT tenant_id FROM openops_executions WHERE id=:id"),
                {"id": execution_id},
            ).mappings().first()
            if not execution:
                raise KeyError("execution not found")
            previous = connection.execute(
                text("""
                    SELECT sequence_no, event_hash FROM openops_audit
                    WHERE execution_id=:id ORDER BY sequence_no DESC LIMIT 1
                """),
                {"id": execution_id},
            ).mappings().first()
            sequence_no = int(previous["sequence_no"]) + 1 if previous else 1
            previous_hash = previous["event_hash"] if previous else ("0" * 64)
            canonical = json.dumps(
                {
                    "execution_id": execution_id,
                    "sequence_no": sequence_no,
                    "event": event,
                    "actor": actor,
                    "timestamp": timestamp,
                    "metadata": metadata,
                    "previous_hash": previous_hash,
                },
                sort_keys=True,
                separators=(",", ":"),
                ensure_ascii=False,
            )
            event_hash = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
            connection.execute(
                text("""
                    INSERT INTO openops_audit(
                        execution_id, tenant_id, sequence_no, event, actor,
                        timestamp, metadata, previous_hash, event_hash
                    ) VALUES (
                        :execution_id, :tenant_id, :sequence_no, :event, :actor,
                        CAST(:timestamp AS TIMESTAMPTZ), CAST(:metadata AS JSONB),
                        :previous_hash, :event_hash
                    )
                """),
                {
                    "execution_id": execution_id,
                    "tenant_id": execution["tenant_id"],
                    "sequence_no": sequence_no,
                    "event": event,
                    "actor": actor,
                    "timestamp": timestamp,
                    "metadata": json.dumps(metadata, separators=(",", ":")),
                    "previous_hash": previous_hash,
                    "event_hash": event_hash,
                },
            )
            return event_hash

    def audits(self, execution_id, tenant_id=None):
        query = "SELECT * FROM openops_audit WHERE execution_id=:id"
        params = {"id": execution_id}
        if tenant_id is not None:
            query += " AND tenant_id=:tenant"
            params["tenant"] = tenant_id
        query += " ORDER BY sequence_no"
        with self._connection() as connection:
            rows = connection.execute(text(query), params).mappings()
            return [dict(row) for row in rows]

    def verify_audit_chain(self, execution_id, tenant_id=None):
        rows = self.audits(execution_id, tenant_id)
        previous_hash = "0" * 64
        for expected_sequence, row in enumerate(rows, start=1):
            if row["sequence_no"] != expected_sequence or row["previous_hash"] != previous_hash:
                return False
            metadata = row["metadata"]
            if isinstance(metadata, str):
                metadata = json.loads(metadata)
            canonical = json.dumps(
                {
                    "execution_id": execution_id,
                    "sequence_no": expected_sequence,
                    "event": row["event"],
                    "actor": row["actor"],
                    "timestamp": row["timestamp"].isoformat() if hasattr(row["timestamp"], "isoformat") else str(row["timestamp"]),
                    "metadata": metadata,
                    "previous_hash": previous_hash,
                },
                sort_keys=True,
                separators=(",", ":"),
                ensure_ascii=False,
            )
            calculated = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
            if calculated != row["event_hash"]:
                return False
            previous_hash = calculated
        return True

    def close(self):
        self.engine.dispose()
