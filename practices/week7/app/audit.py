"""Phase 4: append-only audit event interface."""
from app.observability import Observability


class AuditLog:
    def __init__(self, observability=None):
        self.observability = observability or Observability("logs/audit.jsonl")

    def record(self, actor_id: str, action: str, resource_id: str,
               outcome: str, project_key: str | None = None):
        self.observability.emit(
            "audit",
            actor_id=actor_id,
            action=action,
            resource_id=resource_id,
            outcome=outcome,
            project_key=project_key,
        )
