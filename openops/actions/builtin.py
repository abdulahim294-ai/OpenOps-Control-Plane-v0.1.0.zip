from .base import Action
from .webhook import WebhookDispatch


class RecordEvent(Action):
    name = "record-event"
    rollback_supported = True

    def plan(self, payload):
        return {**super().plan(payload), "side_effects": ["append a local event record"]}

    def execute(self, payload):
        return {"status": "recorded", "event": payload.get("event", "demo")}

    def compensate(self, payload):
        return {"status": "compensated"}


class SendNotification(Action):
    name = "send-notification"
    rollback_supported = False

    def plan(self, payload):
        return {**super().plan(payload), "side_effects": ["simulate an outbound notification"]}

    def execute(self, payload):
        if payload.get("force_failure"):
            raise RuntimeError("simulated action failure")
        return {"status": "simulated", "destination": payload.get("destination", "demo@example.invalid")}


class CreateTicket(Action):
    name = "create-ticket"
    rollback_supported = True

    def plan(self, payload):
        return {**super().plan(payload), "side_effects": ["create a deterministic local ticket record"]}

    def execute(self, payload):
        return {"status": "created", "ticket_id": payload.get("ticket_id", "T-DEMO")}

    def compensate(self, payload):
        return {"status": "closed"}


class DeploymentSimulation(Action):
    name = "deployment-simulation"
    rollback_supported = False

    def plan(self, payload):
        return {
            **super().plan(payload),
            "side_effects": ["simulate a deployment; no external system is contacted"],
        }

    def execute(self, payload):
        return {"status": "simulated", "service": payload.get("service", "service-a")}


ACTIONS = {
    action.name: action
    for action in [
        RecordEvent(),
        SendNotification(),
        CreateTicket(),
        DeploymentSimulation(),
        WebhookDispatch(),
    ]
}
