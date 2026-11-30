from django.db import models
from django.db.models.functions import Lower


class TenantOwned(models.Model):
    """Business row owned by one tenant. Actors are Keycloak subjects, not local users."""

    tenant = models.ForeignKey(
        "tenants.Tenant",
        on_delete=models.PROTECT,
        related_name="%(app_label)s_%(class)s_set",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(null=True, blank=True)
    created_by_sub = models.CharField(max_length=255, blank=True)
    updated_by_sub = models.CharField(max_length=255, blank=True)

    class Meta:
        abstract = True


class TenantEvent(models.Model):
    """Append-only tenant row. It keeps the creator and has no update columns."""

    tenant = models.ForeignKey(
        "tenants.Tenant",
        on_delete=models.PROTECT,
        related_name="%(app_label)s_%(class)s_set",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    created_by_sub = models.CharField(max_length=255, blank=True)

    class Meta:
        abstract = True


class Tenant(models.Model):
    """Root company. Keycloak selects it by email_domain; Postgres isolates its rows."""

    code = models.CharField(max_length=32, unique=True)
    name = models.CharField(max_length=255)
    taxation_number = models.CharField(max_length=100, unique=True)
    email = models.EmailField()
    email_domain = models.CharField(max_length=255, unique=True)
    phone = models.CharField(max_length=30)
    address = models.TextField()
    city = models.CharField(max_length=255, blank=True)
    state = models.CharField(max_length=255, blank=True)
    zip_code = models.CharField(max_length=20, blank=True)
    country = models.CharField(max_length=255, blank=True)
    start_date = models.DateField()
    end_date = models.DateField(null=True, blank=True)
    employee_size = models.PositiveIntegerField()
    admin_email = models.EmailField()
    status = models.CharField(max_length=32, default="active")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "tenant"
        constraints = [
            models.UniqueConstraint(Lower("name"), name="tenant_name_ci_uniq"),
            models.UniqueConstraint(Lower("email"), name="tenant_email_ci_uniq"),
            models.CheckConstraint(
                condition=models.Q(employee_size__gte=0),
                name="tenant_employee_size_nonnegative",
            ),
            models.CheckConstraint(
                condition=models.Q(status__in=["active", "inactive", "suspended"]),
                name="tenant_status_valid",
            ),
        ]

    def __str__(self):
        return self.code
