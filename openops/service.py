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
            self.event(existing, "IDEMPOTENCY_REPLAY", request.actor, {"idempotency_key": request.idempotency_key})
            return existing, True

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
            # A unique database constraint is the final concurrency guard.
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
        decision = self.policy.evaluate(request)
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

        action = ACTIONS[request.action]
        action.validate(request.payload)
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
                return self._execute(execution)
        if self_approval:
            # Raise after leaving the DB transaction so the denial audit event is committed.
            raise ValueError("request owner cannot approve their own execution")

    def cancel(self, execution_id, actor, tenant_id=None):
        with self.store.execution_lock(execution_id):
            execution = self.store.get(execution_id, tenant_id)
            if not execution:
                raise KeyError("execution not found")
            if execution["state"] not in {State.AWAITING_APPROVAL.value, State.FAILED.value}:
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

    def retry(self, execution_id, actor="system", tenant_id=None):
        with self.store.execution_lock(execution_id):
            execution = self.store.get(execution_id, tenant_id)
            if not execution:
                raise KeyError("execution not found")
            if execution["state"] != State.FAILED.value:
                raise ValueError("only failed executions can be retried")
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
        if execution["state"] != State.EXECUTING.value:
            self.transition(execution, State.EXECUTING)
        self.event(execution, "EXECUTION_STARTED", execution["actor"])
        self.event(execution, "ATTEMPT_STARTED", execution["actor"])
        try:
            execution["result"] = ACTIONS[execution["action"]].execute(execution["payload"])
            self.transition(execution, State.SUCCEEDED)
            self.event(execution, "EXECUTION_SUCCEEDED", execution["actor"], execution["result"])
        except Exception as exc:
            # Keep the public result bounded; never return a traceback or credentials.
            execution["result"] = {"error": "action execution failed", "error_type": type(exc).__name__}
            self.transition(execution, State.FAILED)
            self.event(execution, "EXECUTION_FAILED", execution["actor"], {
                "error_type": type(exc).__name__,
            })
        self.store.update(execution)
        return execution
