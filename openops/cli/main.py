import argparse
import json
import os

from openops.domain import ActionRequest
from openops.service import OpenOps
from openops.storage.sqlite import Store


def _store():
    database_url = os.getenv("OPENOPS_DATABASE_URL") or os.getenv("DATABASE_URL")
    if database_url:
        from openops.storage.postgres import PostgresStore
        return PostgresStore(database_url)
    if os.getenv("OPENOPS_ENV", "development").lower() == "production":
        raise RuntimeError("OPENOPS_DATABASE_URL is required in production; refusing SQLite fallback")
    return Store(os.getenv("OPENOPS_DB", "openops.db"))


def main():
    parser = argparse.ArgumentParser(prog="nabadgate")
    sub = parser.add_subparsers(dest="cmd", required=True)
    for command in ["list", "status", "audit", "approve", "reject", "replay", "retry", "recover"]:
        sub.add_parser(command).add_argument("id", nargs="?")
    run = sub.add_parser("run")
    run.add_argument("action")
    run.add_argument("--payload", default="{}")
    run.add_argument("--environment", default="development")
    run.add_argument("--idempotency-key")
    run.add_argument("--actor", default="cli")
    dry = sub.add_parser("dry-run")
    dry.add_argument("action")
    dry.add_argument("--payload", default="{}")
    dry.add_argument("--environment", default="development")
    sub.add_parser("serve")
    sub.add_parser("demo")
    args = parser.parse_args()

    service = OpenOps(Store(":memory:") if args.cmd == "demo" else _store())
    if args.cmd == "serve":
        from openops.api.server import serve
        serve(service)
        return
    if args.cmd == "list":
        print(json.dumps(service.store.list(), indent=2))
        return
    if args.cmd == "status":
        print(json.dumps(service.store.get(args.id), indent=2))
        return
    if args.cmd == "audit":
        print(json.dumps(service.store.audits(args.id), indent=2, default=str))
        return
    if args.cmd == "approve":
        print(json.dumps(service.approve(args.id, "cli"), indent=2))
        return
    if args.cmd == "reject":
        print(json.dumps(service.reject(args.id, "cli"), indent=2))
        return
    if args.cmd == "retry":
        print(json.dumps(service.retry(args.id, "cli"), indent=2))
        return
    if args.cmd == "recover":
        print(json.dumps(service.recover_stale(args.id, "cli"), indent=2))
        return
    if args.cmd in {"run", "dry-run"}:
        request = ActionRequest(
            args.action,
            json.loads(args.payload),
            args.actor,
            getattr(args, "environment", "development"),
            idempotency_key=getattr(args, "idempotency_key", None),
        )
        execution, _ = service.create(request, args.cmd == "dry-run")
        print(json.dumps(execution, indent=2))
        return
    if args.cmd == "replay":
        execution = service.store.get(args.id)
        if not execution:
            raise SystemExit("execution not found")
        request = ActionRequest(
            execution["action"],
            execution["payload"],
            execution["actor"],
            "development",
            idempotency_key=execution.get("idempotency_key"),
            tenant_id=execution.get("tenant_id", "default"),
        )
        print(json.dumps(service.create(request)[0], indent=2))
        return
    if args.cmd == "demo":
        request = ActionRequest(
            "send-notification",
            {"destination": "demo@example.invalid", "message": "safe demonstration"},
            "demo-agent",
            "production",
            idempotency_key="demo-001",
        )
        execution, _ = service.create(request)
        print("AWAITING:", execution["state"], execution["id"])
        execution = service.approve(execution["id"], "demo-operator")
        print("RESULT:", execution["state"])
        replay, _ = service.create(request)
        print("REPLAY SAME ID:", replay["id"] == execution["id"])
        print("AUDIT EVENTS:", len(service.store.audits(execution["id"])))


if __name__ == "__main__":
    main()
