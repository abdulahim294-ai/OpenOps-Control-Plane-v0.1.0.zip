import os
from datetime import datetime, timezone

from openops.domain import *
from openops.policy.engine import PolicyEngine
from openops.risk.engine import RiskEngine
from openops.actions.builtin import ACTIONS


class OpenOps:
    transitions = {
        State.RECEIVED: {State.VALIDATING},
        State.VALIDATING: {State.POLICY_CHECK, State.BLOCKED},
        State.POLICY_CHECK: {State.RISK_ASSESSMENT, State.BLOCKED},
        State.RISK_ASSESSMENT: {State.AWAITING_APPROVAL, State.APPROVED, State.BLOCKED},
        State.AWAITING_APPROVAL: {State.APPROVED, State.REJECTED, State.EXPIRED, State.CANCELLED},
        State.APPROVED: {State.EXECUTING},
        State.EXECUTING: {State.SUCCEEDED, State.FAILED, State.TIMED_OUT},
        State.FAILED: {State.EXECUTING, State.CANCELLED},
        State.TIMED_OUT: {State.EXECUTING, State.CANCELLED},
    }

    def __init__(self, store):
        self.store = store
        self.policy = PolicyEngine()
        self.risk = RiskEngine()

    def event(self, execution, event, actor="system", meta=None):
        self.store.audit(execution["id"], event, actor, now(), meta or {})

    def transition(self, execution, target):
        current = State(execution["state"])
        if current not in self.transitions or target not in self.transitions[current]:
            raise ValueError(f"illegal transition {execution['state']} -> {target.value}")
        execution["state"] = target.value
        execution["updated_at"] = now()

    def create(self, request, dry=False):
        existing = self.store.get_by_key(request.idempotency_key, request.tenant_id)
        if existing:
            self.event(existing, "IDEMPOTENCY_REPLAY", request.actor, {
                "idempotency_key": request.idempotency_key,
            })
            return existing, True

        # Validate action configuration and payload before persisting anything.
        decision = self.policy.evaluate(request)
        action = None
        if decision.allowed:
            action = ACTIONS[request.action]
            action.validate(request.payload)

        execution = Execution(
            actor=request.actor,
            action=request.action,
            payload=request.payload,
            correlation_id=request.correlation_id,
            idempotency_key=request.idempotency_key,
            tenant_id=request.tenant_id,
        ).json()

        try:
            self.store.save(execution)
        except Exception:
            # The database unique constraint remains the final concurrency guard.
            existing = self.store.get_by_key(request.idempotency_key, request.tenant_id)
            if existing:
                self.event(existing, "IDEMPOTENCY_REPLAY", request.actor, {
                    "idempotency_key": request.idempotency_key,
                    "concurrent": True,
                })
                return existing, True
            raise

        self.event(execution, "REQUEST_RECEIVED", request.actor)
        self.transition(execution, State.VALIDATING)
        self.event(execution, "VALIDATED", request.actor)
        execution["policy"] = decision.__dict__
        self.transition(execution, State.POLICY_CHECK)
        self.event(execution, "POLICY_EVALUATED", request.actor, decision.__dict__)
        if not decision.allowed:
            self.transition(execution, State.BLOCKED)
            self.store.update(execution)
            return execution, False

        assessment = self.risk.assess(request, decision)
        execution["risk"] = assessment.__dict__
        self.transition(execution, State.RISK_ASSESSMENT)
        self.event(execution, "RISK_ASSESSED", request.actor, assessment.__dict__)

        risk_gate = (
            assessment.level in {Risk.HIGH.value, Risk.CRITICAL.value}
            or bool(request.payload.get("destructive"))
            or bool(request.payload.get("large_blast_radius"))
        )
        approval_required = decision.approval_required or risk_gate
        if risk_gate and not decision.approval_required:
            reason = "high-risk, destructive, or large-blast-radius request requires human approval"
            execution["policy"]["approval_required"] = True
            execution["policy"]["reasons"] = list(execution["policy"]["reasons"]) + [reason]
            self.event(execution, "RISK_ESCALATED_TO_APPROVAL", request.actor, {"reason": reason})

        plan = action.plan(request.payload)
        plan.update(risk=assessment.level, approval_required=approval_required)
        execution["plan"] = plan

        if dry:
            self.store.update(execution)
            return execution, False
        if approval_required:
            self.transition(execution, State.AWAITING_APPROVAL)
            self.event(execution, "APPROVAL_REQUESTED", request.actor)
            self.store.update(execution)
            return execution, False

        self.transition(execution, State.APPROVED)
        self.store.update(execution)
        return self._execute(execution), False

    def approve(self, execution_id, actor, tenant_id=None):
        self_approval = False
        approved_execution = None
        with self.store.execution_lock(execution_id):
            execution = self.store.get(execution_id, tenant_id)
            if not execution:
                raise KeyError("execution not found")
            if execution["state"] != State.AWAITING_APPROVAL.value:
                raise ValueError("execution is not awaiting approval")
            if execution.get("actor") == actor:
                self.event(execution, "SELF_APPROVAL_DENIED", actor)
                self.store.update(execution)
                self_approval = True
            else:
                self.transition(execution, State.APPROVED)
                self.event(execution, "APPROVED", actor, {"approver": actor})
                self.store.update(execution)
                approved_execution = dict(execution)

        if self_approval:
            raise ValueError("request owner cannot approve their own execution")
        return self._execute(approved_execution)

    def cancel(self, execution_id, actor, tenant_id=None):
        with self.store.execution_lock(execution_id):
            execution = self.store.get(execution_id, tenant_id)
            if not execution:
                raise KeyError("execution not found")
            if execution["state"] not in {
                State.AWAITING_APPROVAL.value,
                State.FAILED.value,
                State.TIMED_OUT.value,
            }:
                raise ValueError("execution cannot be cancelled in current state")
            self.transition(execution, State.CANCELLED)
            self.event(execution, "CANCELLED", actor)
            self.store.update(execution)
            return execution

    def expire(self, execution_id, actor="system", tenant_id=None):
        with self.store.execution_lock(execution_id):
            execution = self.store.get(execution_id, tenant_id)
            if not execution:
                raise KeyError("execution not found")
            if execution["state"] != State.AWAITING_APPROVAL.value:
                raise ValueError("execution is not awaiting approval")
            self.transition(execution, State.EXPIRED)
            self.event(execution, "EXPIRED", actor)
            self.store.update(execution)
            return execution

    def recover_stale(self, execution_id, actor, tenant_id=None, min_age_seconds=None):
        threshold = min_age_seconds
        if threshold is None:
            threshold = int(os.getenv("OPENOPS_EXECUTION_STALE_SECONDS", "90"))
        if isinstance(threshold, bool) or threshold < 30:
            raise ValueError("stale execution threshold must be at least 30 seconds")

        with self.store.execution_lock(execution_id):
            execution = self.store.get(execution_id, tenant_id)
            if not execution:
                raise KeyError("execution not found")
            if execution["state"] != State.EXECUTING.value:
                raise ValueError("execution is not currently executing")

            started = execution.get("attempt_started_at")
            try:
                started_at = datetime.fromisoformat(started)
                if started_at.tzinfo is None:
                    started_at = started_at.replace(tzinfo=timezone.utc)
            except (TypeError, ValueError):
                raise ValueError("execution has no valid attempt start time")

            age = (datetime.now(timezone.utc) - started_at).total_seconds()
            if age < threshold:
                raise ValueError(
                    f"execution is not stale; recovery is available after {threshold} seconds"
                )

            self.transition(execution, State.TIMED_OUT)
            self.event(execution, "EXECUTION_TIMED_OUT", actor, {"age_seconds": int(age)})
            self.store.update(execution)
            return execution

    def retry(self, execution_id, actor="system", tenant_id=None):
        with self.store.execution_lock(execution_id):
            execution = self.store.get(execution_id, tenant_id)
            if not execution:
                raise KeyError("execution not found")
            if execution["state"] not in {State.FAILED.value, State.TIMED_OUT.value}:
                raise ValueError("only failed or timed-out executions can be retried")
            self.transition(execution, State.EXECUTING)
            self.event(execution, "EXECUTION_RETRY", actor)
            self.store.update(execution)
        return self._execute(execution)

    def reject(self, execution_id, actor, reason="rejected", tenant_id=None):
        with self.store.execution_lock(execution_id):
            execution = self.store.get(execution_id, tenant_id)
            if not execution:
                raise KeyError("execution not found")
            if execution["state"] != State.AWAITING_APPROVAL.value:
                raise ValueError("execution is not awaiting approval")
            safe_reason = str(reason)[:500]
            self.transition(execution, State.REJECTED)
            execution["result"] = {"reason": safe_reason}
            self.event(execution, "REJECTED", actor, {"reason": safe_reason})
            self.store.update(execution)
            return execution

    def _execute(self, execution):
        tenant_id = execution.get("tenant_id", "default")
        with self.store.execution_lock(execution["id"]):
            current = self.store.get(execution["id"], tenant_id)
            if not current:
                raise KeyError("execution not found")
            if current["state"] == State.APPROVED.value:
                self.transition(current, State.EXECUTING)
            elif current["state"] != State.EXECUTING.value:
                raise ValueError("execution is not in an executable state")

            current["attempt_started_at"] = now()
            current["attempt_count"] = int(current.get("attempt_count", 0)) + 1
            self.event(current, "EXECUTION_STARTED", current["actor"])
            self.event(current, "ATTEMPT_STARTED", current["actor"])
            self.store.update(current)

        # Keep external I/O outside the transaction and advisory lock.
        # Adapters receive a stable execution ID as a downstream idempotency key.
        action_payload = dict(current["payload"])
        action_payload["_openops_execution_id"] = current["id"]
        action_payload["_openops_tenant_id"] = tenant_id
        succeeded = False
        try:
            result = ACTIONS[current["action"]].execute(action_payload)
            succeeded = True
        except Exception as exc:
            result = {"error": "action execution failed", "error_type": type(exc).__name__}

        with self.store.execution_lock(current["id"]):
            latest = self.store.get(current["id"], tenant_id)
            if not latest:
                raise KeyError("execution not found")
            if latest["state"] != State.EXECUTING.value:
                return latest

            latest["result"] = result
            if succeeded:
                self.transition(latest, State.SUCCEEDED)
                self.event(latest, "EXECUTION_SUCCEEDED", latest["actor"], result)
            else:
                self.transition(latest, State.FAILED)
                self.event(latest, "EXECUTION_FAILED", latest["actor"], {
                    "error_type": result.get("error_type", "ExecutionError"),
                })
            self.store.update(latest)
            return latest
