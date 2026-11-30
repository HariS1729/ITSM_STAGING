from django.db import models
from django.db.models.functions import Lower

from directory.models import Employee
from tenants.models import TenantOwned


class Permission(TenantOwned):
    """Tenant-scoped capability code. Login stays in Keycloak."""

    code = models.CharField(max_length=64)
    name = models.CharField(max_length=150)
    description = models.TextField(blank=True)

    class Meta:
        db_table = "app_permission"
        constraints = [
            models.UniqueConstraint(fields=["tenant", "id"], name="app_permission_tenant_id_uniq"),
            models.UniqueConstraint(fields=["tenant", "code"], name="app_permission_code_uniq"),
        ]

    def __str__(self):
        return self.code


class Role(TenantOwned):
    """Tenant role name. Keycloak authenticates; this role authorizes in-app actions."""

    name = models.CharField(max_length=64)
    description = models.TextField(blank=True)
    permissions = models.ManyToManyField(
        Permission,
        through="RolePermission",
        related_name="roles",
        blank=True,
    )

    class Meta:
        db_table = "app_role"
        constraints = [
            models.UniqueConstraint(fields=["tenant", "id"], name="app_role_tenant_id_uniq"),
            models.UniqueConstraint(Lower("name"), "tenant", name="app_role_name_uniq"),
        ]

    def __str__(self):
        return self.name


class RolePermission(TenantOwned):
    role = models.ForeignKey(Role, on_delete=models.CASCADE, related_name="role_permissions")
    permission = models.ForeignKey(
        Permission,
        on_delete=models.CASCADE,
        related_name="role_permissions",
    )

    class Meta:
        db_table = "app_role_permission"
        constraints = [
            models.UniqueConstraint(
                fields=["tenant", "role", "permission"],
                name="app_role_permission_uniq",
            ),
        ]


class Membership(TenantOwned):
    """Links a directory person to a role. No local password."""

    employee = models.ForeignKey(Employee, on_delete=models.CASCADE, related_name="memberships")
    role = models.ForeignKey(Role, on_delete=models.PROTECT, related_name="memberships")
    status = models.CharField(max_length=32, default="active")

    class Meta:
        db_table = "app_membership"
        constraints = [
            models.UniqueConstraint(fields=["tenant", "id"], name="app_membership_tenant_id_uniq"),
            models.UniqueConstraint(
                fields=["tenant", "employee", "role"],
                name="app_membership_employee_role_uniq",
            ),
            models.CheckConstraint(
                condition=models.Q(status__in=["active", "inactive"]),
                name="app_membership_status_valid",
            ),
        ]
