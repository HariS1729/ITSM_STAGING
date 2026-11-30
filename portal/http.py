import json

from django.http import JsonResponse
from django.shortcuts import get_object_or_404

from accounts.tenant import domain_from_email
from directory.models import Employee
from rbac.models import Membership, RolePermission
from tenants.models import Tenant


def json_error(message, status=400):
    return JsonResponse({"detail": message}, status=status)


def require_auth(request):
    if not request.user.is_authenticated:
        return json_error("Authentication required.", 401)
    return None


def read_json(request):
    if not request.body:
        return {}
    try:
        data = json.loads(request.body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise ValueError("Request body must be JSON.")
    if not isinstance(data, dict):
        raise ValueError("JSON object required.")
    return data


def current_tenant(request):
    domain = domain_from_email(request.user.email)
    if not domain:
        return None
    return Tenant.objects.filter(email_domain=domain).first()


def require_tenant(request):
    denied = require_auth(request)
    if denied is not None:
        return None, denied
    tenant = current_tenant(request)
    if tenant is None:
        return None, json_error("No tenant exists for your email domain. Create one first.", 404)
    return tenant, None


def permission_codes(request, tenant):
    employee = Employee.objects.filter(tenant=tenant, email__iexact=request.user.email).first()
    if employee is None:
        return set()
    role_ids = Membership.objects.filter(
        tenant=tenant,
        employee=employee,
        status="active",
    ).values_list("role_id", flat=True)
    return set(
        RolePermission.objects.filter(tenant=tenant, role_id__in=role_ids).values_list(
            "permission__code",
            flat=True,
        )
    )


def require_permission(request, tenant, code):
    codes = permission_codes(request, tenant)
    if code not in codes and "tenants.manage" not in codes:
        # Bootstrap: if tenant has no memberships yet, allow the signed-in creator.
        if not Membership.objects.filter(tenant=tenant).exists():
            return None
        return json_error("You do not have permission for this action.", 403)
    return None


def get_tenant_or_404(tenant_id):
    return get_object_or_404(Tenant, pk=tenant_id)
