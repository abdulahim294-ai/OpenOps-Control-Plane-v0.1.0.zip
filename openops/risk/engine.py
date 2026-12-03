from openops.domain import RiskAssessment


class RiskEngine:
    def assess(self, request, policy):
        score = 0
        factors = []
        if request.environment == "production":
            score += 40
            factors.append("production target")
        if request.payload.get("destructive"):
            score += 40
            factors.append("destructive operation")
        if request.payload.get("sensitive_data"):
            score += 30
            factors.append("sensitive data")
        if request.action == "send-notification":
            score += 20
            factors.append("simulated external side effect")
        if request.action == "webhook-dispatch":
            score += 50
            factors.append("signed outbound webhook side effect")
        if request.payload.get("large_blast_radius"):
            score += 30
            factors.append("large blast radius")
        level = "CRITICAL" if score >= 80 else "HIGH" if score >= 50 else "MEDIUM" if score >= 20 else "LOW"
        return RiskAssessment(level, score, factors or ["no elevated risk factors detected"])
