from django.db import models

from directory.models import Employee
from tenants.models import TenantEvent


class AuditLog(TenantEvent):
    """Replaces untyped history columns. The actor is an employee, not a local login."""

    entity_type = models.CharField(max_length=64)
    entity_id = models.BigIntegerField()
    action = models.CharField(max_length=64)
    details = models.JSONField(default=dict)
    actor = models.ForeignKey(
        Employee,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="audit_logs",
    )

    class Meta:
        db_table = "audit_log"
        indexes = [
            models.Index(
                fields=["tenant", "entity_type", "entity_id", "created_at"],
                name="audit_entity_idx",
            ),
            models.Index(fields=["tenant", "actor", "created_at"], name="audit_actor_idx"),
        ]
