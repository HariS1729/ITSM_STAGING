from django.db import models
from django.db.models import F

from customers.models import Asset
from directory.models import Employee
from tenants.models import TenantEvent, TenantOwned
from workflows.models import (
    ChangeClosureCode,
    ChangeRiskLevel,
    ChangeType,
    ChangeWorkflow,
    IncidentPriority,
)


class Rfc(TenantOwned):
    title = models.CharField(max_length=255)
    workflow_state = models.ForeignKey(ChangeWorkflow, on_delete=models.PROTECT, related_name="rfcs")
    type = models.ForeignKey(ChangeType, on_delete=models.PROTECT, related_name="rfcs")
    risk_level = models.ForeignKey(ChangeRiskLevel, on_delete=models.PROTECT, related_name="rfcs")
    priority = models.ForeignKey(IncidentPriority, on_delete=models.PROTECT, related_name="rfcs")
    requestor = models.ForeignKey(Employee, on_delete=models.PROTECT, related_name="requested_rfcs")
    change_manager = models.ForeignKey(Employee, on_delete=models.PROTECT, related_name="managed_rfcs")
    implementor = models.ForeignKey(
        Employee,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="implemented_rfcs",
    )
    description = models.TextField(blank=True)
    reason_for_change = models.TextField(blank=True)
    implementation_plan = models.TextField(blank=True)
    backout_plan = models.TextField(blank=True)
    closure_code = models.ForeignKey(
        ChangeClosureCode,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="rfcs",
    )

    class Meta:
        db_table = "rfc"
        constraints = [
            models.UniqueConstraint(fields=["tenant", "id"], name="rfc_tenant_id_uniq"),
        ]
        indexes = [models.Index(fields=["tenant", "-created_at"], name="rfc_created_idx")]

    def __str__(self):
        return self.title


class RfcCabSchedule(TenantOwned):
    rfc = models.ForeignKey(Rfc, on_delete=models.PROTECT, related_name="cab_schedules")
    schedule_start_at = models.DateTimeField()
    schedule_end_at = models.DateTimeField()
    downtime_required = models.BooleanField(default=False)
    cab_comment = models.TextField(blank=True)
    cab_approval_status = models.CharField(max_length=32, default="pending")

    class Meta:
        db_table = "rfc_cab_schedule"
        constraints = [
            models.UniqueConstraint(fields=["tenant", "id"], name="rfc_cab_schedule_tenant_id_uniq"),
            models.CheckConstraint(
                condition=models.Q(cab_approval_status__in=["pending", "approved", "rejected"]),
                name="rfc_cab_status_valid",
            ),
            models.CheckConstraint(
                condition=models.Q(schedule_end_at__gte=F("schedule_start_at")),
                name="rfc_cab_window_valid",
            ),
        ]
        indexes = [
            models.Index(fields=["tenant", "rfc", "schedule_start_at"], name="rfc_cab_schedule_idx"),
        ]


class RfcImplementationLog(TenantOwned):
    rfc = models.ForeignKey(Rfc, on_delete=models.PROTECT, related_name="implementation_logs")
    actual_start_at = models.DateTimeField(null=True, blank=True)
    actual_end_at = models.DateTimeField(null=True, blank=True)
    test_result = models.TextField(blank=True)

    class Meta:
        db_table = "rfc_implementation_log"
        indexes = [
            models.Index(fields=["tenant", "rfc", "created_at"], name="rfc_implementation_idx"),
        ]


class RfcReviewClose(TenantOwned):
    rfc = models.ForeignKey(Rfc, on_delete=models.PROTECT, related_name="reviews")
    pir_outcome = models.TextField(blank=True)
    pir_note = models.TextField(blank=True)

    class Meta:
        db_table = "rfc_review_close"
        indexes = [models.Index(fields=["tenant", "rfc"], name="rfc_review_idx")]


class RfcLinkedAsset(TenantEvent):
    rfc = models.ForeignKey(Rfc, on_delete=models.PROTECT, related_name="linked_assets")
    asset = models.ForeignKey(Asset, on_delete=models.PROTECT, related_name="rfc_links")

    class Meta:
        db_table = "rfc_linked_asset"
        constraints = [
            models.UniqueConstraint(fields=["tenant", "rfc", "asset"], name="rfc_linked_asset_uniq"),
        ]
