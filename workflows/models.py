from django.db import models
from django.db.models.functions import Lower

from directory.models import Employee
from tenants.models import TenantEvent, TenantOwned


class NamedLookup(TenantOwned):
    name = models.CharField(max_length=150)
    sort_order = models.IntegerField()

    class Meta:
        abstract = True


class IncidentWorkflow(NamedLookup):
    requires_approval = models.BooleanField(default=False)

    class Meta:
        db_table = "incident_workflow"
        constraints = [
            models.UniqueConstraint(fields=["tenant", "id"], name="incident_workflow_tenant_id_uniq"),
            models.UniqueConstraint(Lower("name"), "tenant", name="incident_workflow_name_uniq"),
        ]
        indexes = [models.Index(fields=["tenant", "sort_order"], name="incident_workflow_sort_idx")]


class IncidentWorkflowApprover(TenantEvent):
    workflow = models.ForeignKey(IncidentWorkflow, on_delete=models.PROTECT, related_name="approvers")
    employee = models.ForeignKey(Employee, on_delete=models.PROTECT, related_name="incident_approvals")

    class Meta:
        db_table = "incident_workflow_approver"
        constraints = [
            models.UniqueConstraint(
                fields=["tenant", "workflow", "employee"],
                name="incident_workflow_approver_uniq",
            ),
        ]


class IncidentCategory(NamedLookup):
    class Meta:
        db_table = "incident_category"
        constraints = [
            models.UniqueConstraint(fields=["tenant", "id"], name="incident_category_tenant_id_uniq"),
            models.UniqueConstraint(Lower("name"), "tenant", name="incident_category_name_uniq"),
        ]
        indexes = [models.Index(fields=["tenant", "sort_order"], name="incident_category_sort_idx")]


class IncidentSubCategory(NamedLookup):
    category = models.ForeignKey(IncidentCategory, on_delete=models.PROTECT, related_name="sub_categories")

    class Meta:
        db_table = "incident_sub_category"
        constraints = [
            models.UniqueConstraint(fields=["tenant", "id"], name="incident_sub_category_tenant_id_uniq"),
            models.UniqueConstraint(
                "tenant",
                "category",
                Lower("name"),
                name="incident_sub_category_name_uniq",
            ),
        ]
        indexes = [
            models.Index(fields=["tenant", "category", "sort_order"], name="incident_sub_category_sort_idx"),
        ]


class IncidentPriority(NamedLookup):
    name = models.CharField(max_length=100)
    sla_minutes = models.PositiveIntegerField()

    class Meta:
        db_table = "incident_priority"
        constraints = [
            models.UniqueConstraint(fields=["tenant", "id"], name="incident_priority_tenant_id_uniq"),
            models.UniqueConstraint(Lower("name"), "tenant", name="incident_priority_name_uniq"),
            models.CheckConstraint(condition=models.Q(sla_minutes__gt=0), name="incident_priority_sla_positive"),
        ]
        indexes = [models.Index(fields=["tenant", "sort_order"], name="incident_priority_sort_idx")]


class ProblemWorkflow(NamedLookup):
    requires_approval = models.BooleanField(default=False)

    class Meta:
        db_table = "problem_workflow"
        constraints = [
            models.UniqueConstraint(fields=["tenant", "id"], name="problem_workflow_tenant_id_uniq"),
            models.UniqueConstraint(Lower("name"), "tenant", name="problem_workflow_name_uniq"),
        ]
        indexes = [models.Index(fields=["tenant", "sort_order"], name="problem_workflow_sort_idx")]


class ProblemWorkflowApprover(TenantEvent):
    workflow = models.ForeignKey(ProblemWorkflow, on_delete=models.PROTECT, related_name="approvers")
    employee = models.ForeignKey(Employee, on_delete=models.PROTECT, related_name="problem_approvals")

    class Meta:
        db_table = "problem_workflow_approver"
        constraints = [
            models.UniqueConstraint(
                fields=["tenant", "workflow", "employee"],
                name="problem_workflow_approver_uniq",
            ),
        ]


class ChangeWorkflow(NamedLookup):
    requires_approval = models.BooleanField(default=False)

    class Meta:
        db_table = "change_workflow"
        constraints = [
            models.UniqueConstraint(fields=["tenant", "id"], name="change_workflow_tenant_id_uniq"),
            models.UniqueConstraint(Lower("name"), "tenant", name="change_workflow_name_uniq"),
        ]
        indexes = [models.Index(fields=["tenant", "sort_order"], name="change_workflow_sort_idx")]


class ChangeWorkflowApprover(TenantEvent):
    workflow = models.ForeignKey(ChangeWorkflow, on_delete=models.PROTECT, related_name="approvers")
    employee = models.ForeignKey(Employee, on_delete=models.PROTECT, related_name="change_approvals")

    class Meta:
        db_table = "change_workflow_approver"
        constraints = [
            models.UniqueConstraint(
                fields=["tenant", "workflow", "employee"],
                name="change_workflow_approver_uniq",
            ),
        ]


class ChangeType(NamedLookup):
    class Meta:
        db_table = "change_type"
        constraints = [
            models.UniqueConstraint(fields=["tenant", "id"], name="change_type_tenant_id_uniq"),
            models.UniqueConstraint(Lower("name"), "tenant", name="change_type_name_uniq"),
        ]
        indexes = [models.Index(fields=["tenant", "sort_order"], name="change_type_sort_idx")]


class ChangeRiskLevel(NamedLookup):
    class Meta:
        db_table = "change_risk_level"
        constraints = [
            models.UniqueConstraint(fields=["tenant", "id"], name="change_risk_level_tenant_id_uniq"),
            models.UniqueConstraint(Lower("name"), "tenant", name="change_risk_level_name_uniq"),
        ]
        indexes = [models.Index(fields=["tenant", "sort_order"], name="change_risk_level_sort_idx")]


class ChangeClosureCode(NamedLookup):
    class Meta:
        db_table = "change_closure_code"
        constraints = [
            models.UniqueConstraint(fields=["tenant", "id"], name="change_closure_code_tenant_id_uniq"),
            models.UniqueConstraint(Lower("name"), "tenant", name="change_closure_code_name_uniq"),
        ]
        indexes = [models.Index(fields=["tenant", "sort_order"], name="change_closure_code_sort_idx")]
