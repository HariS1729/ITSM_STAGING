from django.db import models

from customers.models import Customer
from directory.models import Employee
from tenants.models import TenantEvent, TenantOwned


class ServiceRequest(TenantOwned):
    title = models.CharField(max_length=255)
    description = models.TextField(blank=True)
    catalog_item = models.CharField(max_length=255)
    requested_for_email = models.EmailField()
    customer = models.ForeignKey(
        Customer,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="service_requests",
    )
    assignee = models.ForeignKey(
        Employee,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="assigned_requests",
    )
    priority = models.CharField(max_length=32, default="medium")
    status = models.CharField(max_length=32, default="submitted")
    needed_by = models.DateField(null=True, blank=True)

    class Meta:
        db_table = "service_request"
        constraints = [
            models.UniqueConstraint(fields=["tenant", "id"], name="service_request_tenant_id_uniq"),
            models.CheckConstraint(
                condition=models.Q(priority__in=["low", "medium", "high", "critical"]),
                name="service_request_priority_valid",
            ),
            models.CheckConstraint(
                condition=models.Q(
                    status__in=[
                        "submitted",
                        "approval",
                        "fulfillment",
                        "completed",
                        "cancelled",
                    ]
                ),
                name="service_request_status_valid",
            ),
        ]
        indexes = [
            models.Index(fields=["tenant", "status"], name="service_request_status_idx"),
            models.Index(fields=["tenant", "-created_at"], name="service_request_created_idx"),
        ]

    def __str__(self):
        return self.title


class Attachment(TenantEvent):
    """File linked to an incident, problem, or service request."""

    entity_type = models.CharField(max_length=32)
    entity_id = models.BigIntegerField()
    file_name = models.CharField(max_length=255)
    content_type = models.CharField(max_length=128, blank=True)
    storage_path = models.CharField(max_length=1024)
    size_bytes = models.PositiveIntegerField(default=0)

    class Meta:
        db_table = "attachment"
        constraints = [
            models.UniqueConstraint(fields=["tenant", "id"], name="attachment_tenant_id_uniq"),
            models.CheckConstraint(
                condition=models.Q(
                    entity_type__in=["incident", "problem", "service_request"]
                ),
                name="attachment_entity_type_valid",
            ),
        ]
        indexes = [
            models.Index(
                fields=["tenant", "entity_type", "entity_id", "created_at"],
                name="attachment_entity_idx",
            ),
        ]


class TicketComment(TenantEvent):
    """Comment on a problem or service request (incidents use IncidentComment)."""

    entity_type = models.CharField(max_length=32)
    entity_id = models.BigIntegerField()
    body = models.TextField()

    class Meta:
        db_table = "ticket_comment"
        constraints = [
            models.UniqueConstraint(fields=["tenant", "id"], name="ticket_comment_tenant_id_uniq"),
            models.CheckConstraint(
                condition=models.Q(entity_type__in=["problem", "service_request"]),
                name="ticket_comment_entity_valid",
            ),
        ]
        indexes = [
            models.Index(
                fields=["tenant", "entity_type", "entity_id", "created_at"],
                name="ticket_comment_entity_idx",
            ),
        ]
