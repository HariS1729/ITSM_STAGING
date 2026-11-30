from django.db import models
from django.db.models.functions import Lower

from customers.models import Customer
from directory.models import Employee
from tenants.models import TenantEvent, TenantOwned


class Project(TenantOwned):
    customer = models.ForeignKey(Customer, on_delete=models.PROTECT, related_name="projects")
    name = models.CharField(max_length=255)
    project_manager = models.ForeignKey(Employee, on_delete=models.PROTECT, related_name="managed_projects")
    start_date = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=32, default="active")

    class Meta:
        db_table = "project"
        constraints = [
            models.UniqueConstraint(fields=["tenant", "id"], name="project_tenant_id_uniq"),
            models.UniqueConstraint(
                "tenant",
                "customer",
                Lower("name"),
                name="project_customer_name_uniq",
            ),
            models.CheckConstraint(
                condition=models.Q(status__in=["active", "on_hold", "closed"]),
                name="project_status_valid",
            ),
        ]
        indexes = [models.Index(fields=["tenant", "status"], name="project_status_idx")]

    def __str__(self):
        return self.name


class Task(TenantOwned):
    project = models.ForeignKey(Project, on_delete=models.PROTECT, related_name="tasks")
    name = models.CharField(max_length=255)
    title = models.CharField(max_length=255)
    assignee = models.ForeignKey(
        Employee,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="assigned_tasks",
    )
    reporter = models.ForeignKey(Employee, on_delete=models.PROTECT, related_name="reported_tasks")
    priority = models.CharField(max_length=32, default="medium")
    status = models.CharField(max_length=32, default="open")

    class Meta:
        db_table = "task"
        constraints = [
            models.UniqueConstraint(fields=["tenant", "id"], name="task_tenant_id_uniq"),
            models.CheckConstraint(
                condition=models.Q(status__in=["open", "in_progress", "done", "cancelled"]),
                name="task_status_valid",
            ),
            models.CheckConstraint(
                condition=models.Q(priority__in=["low", "medium", "high", "critical"]),
                name="task_priority_valid",
            ),
        ]
        indexes = [
            models.Index(fields=["tenant", "assignee", "status"], name="task_assignee_status_idx"),
        ]

    def __str__(self):
        return self.title


class TaskUpdate(TenantEvent):
    task = models.ForeignKey(Task, on_delete=models.PROTECT, related_name="updates")
    body = models.TextField()

    class Meta:
        db_table = "task_update"
        indexes = [models.Index(fields=["tenant", "task", "created_at"], name="task_update_task_idx")]
