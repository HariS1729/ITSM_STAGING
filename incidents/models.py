from django.db import models

from customers.models import Asset, Customer, Service
from directory.models import Employee
from projects.models import Project
from tenants.models import TenantEvent, TenantOwned
from workflows.models import (
    IncidentCategory,
    IncidentPriority,
    IncidentSubCategory,
    IncidentWorkflow,
)


class Incident(TenantOwned):
    title = models.CharField(max_length=255)
    description = models.TextField(blank=True)
    customer = models.ForeignKey(Customer, on_delete=models.PROTECT, related_name="incidents")
    project = models.ForeignKey(
        Project,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="incidents",
    )
    service = models.ForeignKey(
        Service,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="incidents",
    )
    category = models.ForeignKey(IncidentCategory, on_delete=models.PROTECT, related_name="incidents")
    sub_category = models.ForeignKey(IncidentSubCategory, on_delete=models.PROTECT, related_name="incidents")
    priority = models.ForeignKey(IncidentPriority, on_delete=models.PROTECT, related_name="incidents")
    workflow_state = models.ForeignKey(IncidentWorkflow, on_delete=models.PROTECT, related_name="incidents")
    assignee = models.ForeignKey(
        Employee,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="assigned_incidents",
    )
    reporter = models.ForeignKey(
        Employee,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="reported_incidents",
    )
    due_date = models.DateTimeField(null=True, blank=True)
    start_date = models.DateTimeField(null=True, blank=True)
    close_date = models.DateTimeField(null=True, blank=True)
    is_closed = models.BooleanField(default=False)

    class Meta:
        db_table = "incident"
        constraints = [
            models.UniqueConstraint(fields=["tenant", "id"], name="incident_tenant_id_uniq"),
        ]
        indexes = [
            models.Index(fields=["tenant", "assignee", "is_closed"], name="incident_queue_idx"),
            models.Index(fields=["tenant", "-created_at"], name="incident_created_idx"),
        ]

    def __str__(self):
        return self.title


class IncidentComment(TenantEvent):
    incident = models.ForeignKey(Incident, on_delete=models.PROTECT, related_name="comments")
    body = models.TextField()

    class Meta:
        db_table = "incident_comment"
        constraints = [
            models.UniqueConstraint(fields=["tenant", "id"], name="incident_comment_tenant_id_uniq"),
        ]
        indexes = [
            models.Index(fields=["tenant", "incident", "created_at"], name="incident_comment_idx"),
        ]


class IncidentAttachment(TenantEvent):
    incident = models.ForeignKey(Incident, on_delete=models.PROTECT, related_name="attachments")
    comment = models.ForeignKey(
        IncidentComment,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="attachments",
    )
    attachment_location = models.CharField(max_length=1024)

    class Meta:
        db_table = "incident_attachment"
        indexes = [
            models.Index(fields=["tenant", "incident", "created_at"], name="incident_attachment_idx"),
        ]


class IncidentRfc(TenantEvent):
    incident = models.ForeignKey(Incident, on_delete=models.PROTECT, related_name="rfc_links")
    rfc = models.ForeignKey("changes.Rfc", on_delete=models.PROTECT, related_name="incident_links")

    class Meta:
        db_table = "incident_rfc"
        constraints = [
            models.UniqueConstraint(
                fields=["tenant", "incident", "rfc"],
                name="incident_rfc_uniq",
            ),
        ]


class IncidentAsset(TenantEvent):
    incident = models.ForeignKey(Incident, on_delete=models.PROTECT, related_name="incident_assets")
    asset = models.ForeignKey(Asset, on_delete=models.PROTECT, related_name="incident_assets")
    customer = models.ForeignKey(Customer, on_delete=models.PROTECT, related_name="incident_assets")
    service = models.ForeignKey(
        Service,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="incident_assets",
    )

    class Meta:
        db_table = "incident_asset"
        constraints = [
            models.UniqueConstraint(
                fields=["tenant", "incident", "asset"],
                name="incident_asset_uniq",
            ),
        ]
