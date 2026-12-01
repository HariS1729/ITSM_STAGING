from django.db import models

from directory.models import Employee
from tenants.models import TenantEvent, TenantOwned
from workflows.models import (
    IncidentCategory,
    IncidentPriority,
    IncidentSubCategory,
    ProblemWorkflow,
)


class Problem(TenantOwned):
    problem_statement = models.CharField(max_length=255)
    description = models.TextField(blank=True)
    category = models.ForeignKey(IncidentCategory, on_delete=models.PROTECT, related_name="problems")
    sub_category = models.ForeignKey(IncidentSubCategory, on_delete=models.PROTECT, related_name="problems")
    workflow_state = models.ForeignKey(ProblemWorkflow, on_delete=models.PROTECT, related_name="problems")
    priority = models.ForeignKey(IncidentPriority, on_delete=models.PROTECT, related_name="problems")
    approver = models.ForeignKey(
        Employee,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="problem_approvals_assigned",
    )
    approved_at = models.DateTimeField(null=True, blank=True)
    target_resolution_at = models.DateTimeField(null=True, blank=True)
    actual_resolution_at = models.DateTimeField(null=True, blank=True)
    root_cause_analysis = models.TextField(blank=True)
    workaround = models.TextField(blank=True)
    closure_date = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "problem"
        constraints = [
            models.UniqueConstraint(fields=["tenant", "id"], name="problem_tenant_id_uniq"),
        ]
        indexes = [models.Index(fields=["tenant", "-created_at"], name="problem_created_idx")]

    def __str__(self):
        return self.problem_statement


class ProblemLinkedTicket(TenantEvent):
    """Link an incident or service request to a problem record."""

    problem = models.ForeignKey(Problem, on_delete=models.PROTECT, related_name="linked_tickets")
    entity_type = models.CharField(max_length=32)
    entity_id = models.BigIntegerField()

    class Meta:
        db_table = "problem_linked_ticket"
        constraints = [
            models.UniqueConstraint(
                fields=["tenant", "id"],
                name="problem_linked_ticket_tenant_id_uniq",
            ),
            models.UniqueConstraint(
                fields=["tenant", "problem", "entity_type", "entity_id"],
                name="problem_linked_ticket_uniq",
            ),
            models.CheckConstraint(
                condition=models.Q(entity_type__in=["incident", "service_request"]),
                name="problem_linked_ticket_entity_valid",
            ),
        ]
        indexes = [
            models.Index(
                fields=["tenant", "problem", "created_at"],
                name="problem_linked_ticket_idx",
            ),
            models.Index(
                fields=["tenant", "entity_type", "entity_id"],
                name="problem_linked_entity_idx",
            ),
        ]

    def __str__(self):
        return f"{self.entity_type}:{self.entity_id} → problem {self.problem_id}"
