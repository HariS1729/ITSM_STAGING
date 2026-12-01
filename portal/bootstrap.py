from django.utils import timezone

from rbac.models import Membership, Permission, Role, RolePermission
from workflows.models import (
    IncidentCategory,
    IncidentPriority,
    IncidentSubCategory,
    IncidentWorkflow,
    ProblemWorkflow,
)

DEFAULT_PERMISSIONS = (
    ("tenants.manage", "Manage tenants"),
    ("users.manage", "Manage users"),
    ("roles.manage", "Manage roles and permissions"),
    ("incidents.manage", "Manage incidents"),
    ("problems.manage", "Manage problems"),
    ("requests.manage", "Manage service requests"),
    ("attachments.manage", "Manage attachments"),
    ("resources.manage", "Manage tenant resources"),
    ("reports.view", "View reports"),
)

ADMIN_CODES = {code for code, _ in DEFAULT_PERMISSIONS}
AGENT_CODES = {
    "incidents.manage",
    "problems.manage",
    "requests.manage",
    "attachments.manage",
    "resources.manage",
    "reports.view",
}
VIEWER_CODES = {"reports.view"}


def actor_sub(request):
    claims = request.session.get("keycloak_claims") or {}
    return str(claims.get("sub") or "")


def seed_tenant_defaults(tenant, actor=""):
    """Create RBAC catalog and ticket lookup rows for a new tenant."""
    now = timezone.now()
    perms = {}
    for code, name in DEFAULT_PERMISSIONS:
        perm, _ = Permission.objects.get_or_create(
            tenant=tenant,
            code=code,
            defaults={
                "name": name,
                "description": name,
                "created_by_sub": actor,
                "updated_at": now,
            },
        )
        perms[code] = perm

    def ensure_role(name, description, codes):
        role, _ = Role.objects.get_or_create(
            tenant=tenant,
            name=name,
            defaults={
                "description": description,
                "created_by_sub": actor,
                "updated_at": now,
            },
        )
        for code in codes:
            RolePermission.objects.get_or_create(
                tenant=tenant,
                role=role,
                permission=perms[code],
                defaults={"created_by_sub": actor, "updated_at": now},
            )
        return role

    admin = ensure_role("Admin", "Full tenant access", ADMIN_CODES)
    ensure_role("Agent", "Work incidents, problems, and requests", AGENT_CODES)
    ensure_role("Viewer", "Read reports only", VIEWER_CODES)

    category, _ = IncidentCategory.objects.get_or_create(
        tenant=tenant,
        name="General",
        defaults={"sort_order": 1, "created_by_sub": actor, "updated_at": now},
    )
    IncidentSubCategory.objects.get_or_create(
        tenant=tenant,
        category=category,
        name="Other",
        defaults={"sort_order": 1, "created_by_sub": actor, "updated_at": now},
    )
    for order, (name, minutes) in enumerate(
        (("Low", 2880), ("Medium", 1440), ("High", 480), ("Critical", 120)),
        start=1,
    ):
        IncidentPriority.objects.get_or_create(
            tenant=tenant,
            name=name,
            defaults={
                "sort_order": order,
                "sla_minutes": minutes,
                "created_by_sub": actor,
                "updated_at": now,
            },
        )
    for order, name in enumerate(("New", "In Progress", "Resolved", "Closed"), start=1):
        IncidentWorkflow.objects.get_or_create(
            tenant=tenant,
            name=name,
            defaults={
                "sort_order": order,
                "requires_approval": False,
                "created_by_sub": actor,
                "updated_at": now,
            },
        )
        ProblemWorkflow.objects.get_or_create(
            tenant=tenant,
            name=name,
            defaults={
                "sort_order": order,
                "requires_approval": False,
                "created_by_sub": actor,
                "updated_at": now,
            },
        )
    return admin


def ensure_employee_and_admin(tenant, user, claims, actor=""):
    from directory.models import Employee

    email = str(claims.get("email") or user.email or "").strip()
    first = str(claims.get("given_name") or user.first_name or "").strip() or "User"
    last = str(claims.get("family_name") or user.last_name or "").strip() or "Account"
    subject = str(claims.get("sub") or "").strip()
    employee, _ = Employee.objects.get_or_create(
        tenant=tenant,
        email=email,
        defaults={
            "first_name": first,
            "last_name": last,
            "keycloak_sub": subject,
            "status": "active",
            "created_by_sub": actor or subject,
        },
    )
    if subject and employee.keycloak_sub != subject:
        employee.keycloak_sub = subject
        employee.first_name = first
        employee.last_name = last
        employee.save(update_fields=["keycloak_sub", "first_name", "last_name", "updated_at"])

    admin = Role.objects.filter(tenant=tenant, name="Admin").first()
    if admin is None:
        admin = seed_tenant_defaults(tenant, actor=actor or subject)
    Membership.objects.get_or_create(
        tenant=tenant,
        employee=employee,
        role=admin,
        defaults={"status": "active", "created_by_sub": actor or subject},
    )
    return employee
