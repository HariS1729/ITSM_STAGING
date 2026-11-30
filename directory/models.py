from django.db import models
from django.db.models.functions import Lower

from tenants.models import TenantOwned


class Employee(TenantOwned):
    """Directory person. Keycloak owns the login; this row owns the HR attributes."""

    employee_code = models.CharField(max_length=64, null=True, blank=True)
    first_name = models.CharField(max_length=100)
    middle_name = models.CharField(max_length=100, blank=True)
    last_name = models.CharField(max_length=100)
    email = models.EmailField()
    phone = models.CharField(max_length=30, blank=True)
    designation = models.CharField(max_length=150, blank=True)
    reporting_mgr = models.ForeignKey(
        "self",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="reports",
    )
    keycloak_sub = models.CharField(max_length=255, blank=True)
    status = models.CharField(max_length=32, default="active")
    joined_date = models.DateField(null=True, blank=True)

    class Meta:
        db_table = "employee"
        constraints = [
            models.UniqueConstraint(fields=["tenant", "id"], name="employee_tenant_id_uniq"),
            models.UniqueConstraint(Lower("email"), "tenant", name="employee_email_ci_uniq"),
            models.UniqueConstraint(
                fields=["tenant", "employee_code"],
                condition=models.Q(employee_code__isnull=False),
                name="employee_code_uniq",
            ),
            models.UniqueConstraint(
                fields=["tenant", "keycloak_sub"],
                condition=~models.Q(keycloak_sub=""),
                name="employee_keycloak_sub_uniq",
            ),
            models.CheckConstraint(
                condition=models.Q(status__in=["active", "inactive"]),
                name="employee_status_valid",
            ),
        ]
        indexes = [
            models.Index(fields=["tenant", "last_name", "first_name"], name="employee_name_idx"),
        ]

    def __str__(self):
        return self.email
