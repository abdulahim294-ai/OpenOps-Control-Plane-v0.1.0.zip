from openops.domain import PolicyDecision


class PolicyEngine:
    ALLOWED_ACTIONS = {
        "record-event",
        "send-notification",
        "create-ticket",
        "deployment-simulation",
        "webhook-dispatch",
    }

    def evaluate(self, request):
        reasons = []
        allowed = True

        if request.action not in self.ALLOWED_ACTIONS:
            allowed = False
            reasons.append("unknown action")
        if not request.action:
            allowed = False
            reasons.append("action is required")
        if request.environment == "production":
            reasons.append("target environment is production")
        if request.payload.get("sensitive_data"):
            reasons.append("sensitive data declared")
        if request.action == "webhook-dispatch":
            reasons.append("outbound connector call")
        approval = (
            request.environment == "production"
            or request.action in {"send-notification", "webhook-dispatch"}
            or bool(request.payload.get("sensitive_data"))
        )
        risk = (
            "HIGH"
            if request.environment == "production"
            or request.payload.get("sensitive_data")
            or request.action == "webhook-dispatch"
            else ("MEDIUM" if request.action == "send-notification" else "LOW")
        )
        return PolicyDecision(
            allowed,
            approval,
            reasons or ["request matches baseline policy"],
            risk,
        )
