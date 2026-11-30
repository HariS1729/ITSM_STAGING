from datetime import datetime
from pathlib import Path

from django.conf import settings
from django.db.models import Count
from django.http import FileResponse, JsonResponse
from django.utils import timezone
from django.views.decorators.http import require_http_methods

from accounts.tenant import set_tenant_id
from customers.models import Customer
from directory.models import Employee
from incidents.models import Incident
from portal.bootstrap import actor_sub, ensure_employee_and_admin, seed_tenant_defaults
from portal.http import (
    current_tenant,
    json_error,
    permission_codes,
    read_json,
    require_auth,
    require_permission,
    require_tenant,
)
from problems.models import Problem
from rbac.models import Membership, Permission, Role, RolePermission
from servicereqs.models import Attachment, ServiceRequest
from tenants.models import Tenant
from workflows.models import (
    IncidentCategory,
    IncidentPriority,
    IncidentSubCategory,
    IncidentWorkflow,
    ProblemWorkflow,
)


def _iso(value):
    if value is None:
        return None
    if hasattr(value, "isoformat"):
        return value.isoformat()
    return str(value)


def _tenant_payload(tenant):
    return {
        "id": tenant.id,
        "code": tenant.code,
        "name": tenant.name,
        "email": tenant.email,
        "email_domain": tenant.email_domain,
        "phone": tenant.phone,
        "address": tenant.address,
        "city": tenant.city,
        "state": tenant.state,
        "zip_code": tenant.zip_code,
        "country": tenant.country,
        "start_date": _iso(tenant.start_date),
        "end_date": _iso(tenant.end_date),
        "employee_size": tenant.employee_size,
        "admin_email": tenant.admin_email,
        "status": tenant.status,
    }


def _employee_payload(employee):
    return {
        "id": employee.id,
        "first_name": employee.first_name,
        "last_name": employee.last_name,
        "email": employee.email,
        "phone": employee.phone,
        "designation": employee.designation,
        "status": employee.status,
        "keycloak_sub": employee.keycloak_sub,
        "roles": [
            {"id": m.role_id, "name": m.role.name, "status": m.status}
            for m in employee.memberships.select_related("role").all()
        ],
    }


@require_http_methods(["GET"])
def api_session(request):
    denied = require_auth(request)
    if denied is not None:
        return denied
    tenant = current_tenant(request)
    payload = {
        "email": request.user.email,
        "first_name": request.user.first_name,
        "last_name": request.user.last_name,
        "domain": (request.user.email or "").rsplit("@", 1)[-1].lower() if request.user.email else "",
        "tenant": _tenant_payload(tenant) if tenant else None,
        "permissions": sorted(permission_codes(request, tenant)) if tenant else [],
    }
    return JsonResponse(payload)


@require_http_methods(["GET", "POST"])
def api_tenants(request):
    denied = require_auth(request)
    if denied is not None:
        return denied
    if request.method == "GET":
        tenant = current_tenant(request)
        results = [_tenant_payload(tenant)] if tenant else []
        return JsonResponse({"results": results})

    try:
        data = read_json(request)
    except ValueError as exc:
        return json_error(str(exc))

    domain = (request.user.email or "").rsplit("@", 1)[-1].lower()
    if not domain:
        return json_error("Signed-in email has no domain.")
    if Tenant.objects.filter(email_domain=domain).exists():
        return json_error("A tenant already exists for your email domain.", 409)

    required = ["code", "name", "taxation_number", "email", "phone", "address", "start_date", "employee_size", "admin_email"]
    missing = [key for key in required if not str(data.get(key, "")).strip()]
    if missing:
        return json_error(f"Missing fields: {', '.join(missing)}")

    try:
        start_date = datetime.strptime(str(data["start_date"])[:10], "%Y-%m-%d").date()
    except ValueError:
        return json_error("start_date must be YYYY-MM-DD.")

    actor = actor_sub(request)
    tenant = Tenant.objects.create(
        code=str(data["code"]).strip()[:32],
        name=str(data["name"]).strip()[:255],
        taxation_number=str(data["taxation_number"]).strip()[:100],
        email=str(data["email"]).strip(),
        email_domain=domain,
        phone=str(data["phone"]).strip()[:30],
        address=str(data["address"]).strip(),
        city=str(data.get("city") or "").strip()[:255],
        state=str(data.get("state") or "").strip()[:255],
        zip_code=str(data.get("zip_code") or "").strip()[:20],
        country=str(data.get("country") or "").strip()[:255],
        start_date=start_date,
        employee_size=int(data["employee_size"]),
        admin_email=str(data["admin_email"]).strip(),
        status=str(data.get("status") or "active"),
    )
    set_tenant_id(tenant.id)
    seed_tenant_defaults(tenant, actor=actor)
    claims = request.session.get("keycloak_claims") or {"email": request.user.email, "sub": actor}
    ensure_employee_and_admin(tenant, request.user, claims, actor=actor)
    return JsonResponse(_tenant_payload(tenant), status=201)


@require_http_methods(["GET", "POST"])
def api_users(request):
    tenant, denied = require_tenant(request)
    if denied is not None:
        return denied
    if request.method == "GET":
        denied = require_permission(request, tenant, "users.manage")
        if denied is not None and "reports.view" not in permission_codes(request, tenant):
            # Allow read if they can manage tickets too
            if require_permission(request, tenant, "incidents.manage") is not None:
                return denied
        people = Employee.objects.filter(tenant=tenant).prefetch_related("memberships__role").order_by("last_name", "first_name")
        return JsonResponse({"results": [_employee_payload(person) for person in people]})

    denied = require_permission(request, tenant, "users.manage")
    if denied is not None:
        return denied
    try:
        data = read_json(request)
    except ValueError as exc:
        return json_error(str(exc))
    email = str(data.get("email") or "").strip()
    if not email or "@" not in email:
        return json_error("Valid email is required.")
    if domain_mismatch(email, tenant.email_domain):
        return json_error(f"User email must use @{tenant.email_domain}.")
    actor = actor_sub(request)
    employee = Employee.objects.create(
        tenant=tenant,
        first_name=str(data.get("first_name") or "").strip()[:100] or "User",
        last_name=str(data.get("last_name") or "").strip()[:100] or "Account",
        email=email,
        phone=str(data.get("phone") or "").strip()[:30],
        designation=str(data.get("designation") or "").strip()[:150],
        status=str(data.get("status") or "active"),
        created_by_sub=actor,
    )
    role_id = data.get("role_id")
    if role_id:
        role = Role.objects.filter(tenant=tenant, pk=role_id).first()
        if role is None:
            return json_error("Role not found.", 404)
        Membership.objects.create(
            tenant=tenant,
            employee=employee,
            role=role,
            status="active",
            created_by_sub=actor,
        )
    return JsonResponse(_employee_payload(employee), status=201)


def domain_mismatch(email, domain):
    return email.rsplit("@", 1)[-1].lower() != domain.lower()


@require_http_methods(["GET", "POST"])
def api_roles(request):
    tenant, denied = require_tenant(request)
    if denied is not None:
        return denied
    if request.method == "GET":
        roles = Role.objects.filter(tenant=tenant).prefetch_related("role_permissions__permission")
        return JsonResponse(
            {
                "results": [
                    {
                        "id": role.id,
                        "name": role.name,
                        "description": role.description,
                        "permissions": [
                            {
                                "id": link.permission_id,
                                "code": link.permission.code,
                                "name": link.permission.name,
                            }
                            for link in role.role_permissions.all()
                        ],
                    }
                    for role in roles
                ]
            }
        )

    denied = require_permission(request, tenant, "roles.manage")
    if denied is not None:
        return denied
    try:
        data = read_json(request)
    except ValueError as exc:
        return json_error(str(exc))
    name = str(data.get("name") or "").strip()
    if not name:
        return json_error("Role name is required.")
    actor = actor_sub(request)
    role = Role.objects.create(
        tenant=tenant,
        name=name[:64],
        description=str(data.get("description") or "").strip(),
        created_by_sub=actor,
        updated_at=timezone.now(),
    )
    for perm_id in data.get("permission_ids") or []:
        permission = Permission.objects.filter(tenant=tenant, pk=perm_id).first()
        if permission:
            RolePermission.objects.get_or_create(
                tenant=tenant,
                role=role,
                permission=permission,
                defaults={"created_by_sub": actor},
            )
    return JsonResponse({"id": role.id, "name": role.name, "description": role.description}, status=201)


@require_http_methods(["GET"])
def api_permissions(request):
    tenant, denied = require_tenant(request)
    if denied is not None:
        return denied
    perms = Permission.objects.filter(tenant=tenant).order_by("code")
    return JsonResponse(
        {
            "results": [
                {"id": item.id, "code": item.code, "name": item.name, "description": item.description}
                for item in perms
            ]
        }
    )


def _ensure_lookups(tenant, actor):
    if not IncidentCategory.objects.filter(tenant=tenant).exists():
        seed_tenant_defaults(tenant, actor=actor)


@require_http_methods(["GET", "POST"])
def api_incidents(request):
    tenant, denied = require_tenant(request)
    if denied is not None:
        return denied
    if request.method == "GET":
        rows = (
            Incident.objects.filter(tenant=tenant)
            .select_related("customer", "priority", "workflow_state", "assignee")
            .order_by("-created_at")[:200]
        )
        return JsonResponse(
            {
                "results": [
                    {
                        "id": row.id,
                        "title": row.title,
                        "description": row.description,
                        "customer": row.customer.name if row.customer_id else "",
                        "priority": row.priority.name if row.priority_id else "",
                        "workflow_state": row.workflow_state.name if row.workflow_state_id else "",
                        "assignee": f"{row.assignee.first_name} {row.assignee.last_name}".strip()
                        if row.assignee_id
                        else "",
                        "is_closed": row.is_closed,
                        "created_at": _iso(row.created_at),
                    }
                    for row in rows
                ]
            }
        )

    denied = require_permission(request, tenant, "incidents.manage")
    if denied is not None:
        return denied
    try:
        data = read_json(request)
    except ValueError as exc:
        return json_error(str(exc))
    title = str(data.get("title") or "").strip()
    if not title:
        return json_error("Title is required.")
    actor = actor_sub(request)
    _ensure_lookups(tenant, actor)
    customer_name = str(data.get("customer_name") or "Default Customer").strip()
    customer, _ = Customer.objects.get_or_create(
        tenant=tenant,
        name=customer_name,
        defaults={
            "contact_email": request.user.email or "ops@example.com",
            "status": "active",
            "created_by_sub": actor,
        },
    )
    category = IncidentCategory.objects.filter(tenant=tenant).order_by("sort_order").first()
    sub = IncidentSubCategory.objects.filter(tenant=tenant, category=category).order_by("sort_order").first()
    priority_name = str(data.get("priority") or "Medium").strip()
    priority = IncidentPriority.objects.filter(tenant=tenant, name__iexact=priority_name).first()
    if priority is None:
        priority = IncidentPriority.objects.filter(tenant=tenant).order_by("sort_order").first()
    workflow = IncidentWorkflow.objects.filter(tenant=tenant).order_by("sort_order").first()
    incident = Incident.objects.create(
        tenant=tenant,
        title=title[:255],
        description=str(data.get("description") or "").strip(),
        customer=customer,
        category=category,
        sub_category=sub,
        priority=priority,
        workflow_state=workflow,
        created_by_sub=actor,
    )
    return JsonResponse(
        {
            "id": incident.id,
            "title": incident.title,
            "description": incident.description,
            "priority": incident.priority.name,
            "workflow_state": incident.workflow_state.name,
            "created_at": _iso(incident.created_at),
        },
        status=201,
    )


@require_http_methods(["GET", "POST"])
def api_problems(request):
    tenant, denied = require_tenant(request)
    if denied is not None:
        return denied
    if request.method == "GET":
        rows = (
            Problem.objects.filter(tenant=tenant)
            .select_related("priority", "workflow_state")
            .order_by("-created_at")[:200]
        )
        return JsonResponse(
            {
                "results": [
                    {
                        "id": row.id,
                        "problem_statement": row.problem_statement,
                        "description": row.description,
                        "priority": row.priority.name if row.priority_id else "",
                        "workflow_state": row.workflow_state.name if row.workflow_state_id else "",
                        "created_at": _iso(row.created_at),
                    }
                    for row in rows
                ]
            }
        )

    denied = require_permission(request, tenant, "problems.manage")
    if denied is not None:
        return denied
    try:
        data = read_json(request)
    except ValueError as exc:
        return json_error(str(exc))
    statement = str(data.get("problem_statement") or data.get("title") or "").strip()
    if not statement:
        return json_error("Problem statement is required.")
    actor = actor_sub(request)
    _ensure_lookups(tenant, actor)
    category = IncidentCategory.objects.filter(tenant=tenant).order_by("sort_order").first()
    sub = IncidentSubCategory.objects.filter(tenant=tenant, category=category).order_by("sort_order").first()
    priority = IncidentPriority.objects.filter(tenant=tenant).order_by("sort_order").first()
    workflow = ProblemWorkflow.objects.filter(tenant=tenant).order_by("sort_order").first()
    problem = Problem.objects.create(
        tenant=tenant,
        problem_statement=statement[:255],
        description=str(data.get("description") or "").strip(),
        category=category,
        sub_category=sub,
        priority=priority,
        workflow_state=workflow,
        created_by_sub=actor,
    )
    return JsonResponse(
        {
            "id": problem.id,
            "problem_statement": problem.problem_statement,
            "description": problem.description,
            "created_at": _iso(problem.created_at),
        },
        status=201,
    )


@require_http_methods(["GET", "POST"])
def api_service_requests(request):
    tenant, denied = require_tenant(request)
    if denied is not None:
        return denied
    if request.method == "GET":
        rows = ServiceRequest.objects.filter(tenant=tenant).order_by("-created_at")[:200]
        return JsonResponse(
            {
                "results": [
                    {
                        "id": row.id,
                        "title": row.title,
                        "description": row.description,
                        "catalog_item": row.catalog_item,
                        "requested_for_email": row.requested_for_email,
                        "priority": row.priority,
                        "status": row.status,
                        "needed_by": _iso(row.needed_by),
                        "created_at": _iso(row.created_at),
                    }
                    for row in rows
                ]
            }
        )

    denied = require_permission(request, tenant, "requests.manage")
    if denied is not None:
        return denied
    try:
        data = read_json(request)
    except ValueError as exc:
        return json_error(str(exc))
    title = str(data.get("title") or "").strip()
    catalog = str(data.get("catalog_item") or "").strip()
    if not title or not catalog:
        return json_error("title and catalog_item are required.")
    needed_by = None
    if data.get("needed_by"):
        try:
            needed_by = datetime.strptime(str(data["needed_by"])[:10], "%Y-%m-%d").date()
        except ValueError:
            return json_error("needed_by must be YYYY-MM-DD.")
    actor = actor_sub(request)
    row = ServiceRequest.objects.create(
        tenant=tenant,
        title=title[:255],
        description=str(data.get("description") or "").strip(),
        catalog_item=catalog[:255],
        requested_for_email=str(data.get("requested_for_email") or request.user.email).strip(),
        priority=str(data.get("priority") or "medium"),
        status=str(data.get("status") or "submitted"),
        needed_by=needed_by,
        created_by_sub=actor,
    )
    return JsonResponse(
        {
            "id": row.id,
            "title": row.title,
            "catalog_item": row.catalog_item,
            "status": row.status,
            "created_at": _iso(row.created_at),
        },
        status=201,
    )


@require_http_methods(["GET", "POST"])
def api_attachments(request):
    tenant, denied = require_tenant(request)
    if denied is not None:
        return denied
    if request.method == "GET":
        entity_type = request.GET.get("entity_type", "")
        entity_id = request.GET.get("entity_id")
        rows = Attachment.objects.filter(tenant=tenant).order_by("-created_at")
        if entity_type:
            rows = rows.filter(entity_type=entity_type)
        if entity_id:
            rows = rows.filter(entity_id=entity_id)
        return JsonResponse(
            {
                "results": [
                    {
                        "id": row.id,
                        "entity_type": row.entity_type,
                        "entity_id": row.entity_id,
                        "file_name": row.file_name,
                        "content_type": row.content_type,
                        "size_bytes": row.size_bytes,
                        "created_at": _iso(row.created_at),
                        "download_url": f"/api/attachments/{row.id}/download/",
                    }
                    for row in rows[:200]
                ]
            }
        )

    denied = require_permission(request, tenant, "attachments.manage")
    if denied is not None:
        return denied
    upload = request.FILES.get("file")
    entity_type = request.POST.get("entity_type", "").strip()
    entity_id = request.POST.get("entity_id", "").strip()
    if upload is None or entity_type not in {"incident", "problem", "service_request"} or not entity_id.isdigit():
        return json_error("file, entity_type, and entity_id are required.")
    entity_id = int(entity_id)
    if entity_type == "incident" and not Incident.objects.filter(tenant=tenant, pk=entity_id).exists():
        return json_error("Incident not found.", 404)
    if entity_type == "problem" and not Problem.objects.filter(tenant=tenant, pk=entity_id).exists():
        return json_error("Problem not found.", 404)
    if entity_type == "service_request" and not ServiceRequest.objects.filter(tenant=tenant, pk=entity_id).exists():
        return json_error("Service request not found.", 404)

    media = Path(settings.MEDIA_ROOT) / "attachments" / str(tenant.id) / entity_type / str(entity_id)
    media.mkdir(parents=True, exist_ok=True)
    safe_name = Path(upload.name).name
    target = media / f"{timezone.now().strftime('%Y%m%d%H%M%S')}_{safe_name}"
    with target.open("wb") as handle:
        for chunk in upload.chunks():
            handle.write(chunk)
    actor = actor_sub(request)
    row = Attachment.objects.create(
        tenant=tenant,
        entity_type=entity_type,
        entity_id=entity_id,
        file_name=safe_name[:255],
        content_type=upload.content_type or "",
        storage_path=str(target),
        size_bytes=upload.size,
        created_by_sub=actor,
    )
    return JsonResponse(
        {
            "id": row.id,
            "file_name": row.file_name,
            "entity_type": row.entity_type,
            "entity_id": row.entity_id,
            "download_url": f"/api/attachments/{row.id}/download/",
        },
        status=201,
    )


@require_http_methods(["GET"])
def api_attachment_download(request, attachment_id):
    tenant, denied = require_tenant(request)
    if denied is not None:
        return denied
    row = Attachment.objects.filter(tenant=tenant, pk=attachment_id).first()
    if row is None:
        return json_error("Attachment not found.", 404)
    path = Path(row.storage_path)
    if not path.is_file():
        return json_error("File missing on disk.", 404)
    return FileResponse(path.open("rb"), as_attachment=True, filename=row.file_name)


@require_http_methods(["GET"])
def api_reports(request):
    tenant, denied = require_tenant(request)
    if denied is not None:
        return denied
    denied = require_permission(request, tenant, "reports.view")
    if denied is not None:
        return denied
    incident_by_state = list(
        Incident.objects.filter(tenant=tenant)
        .values("workflow_state__name")
        .annotate(total=Count("id"))
        .order_by("workflow_state__name")
    )
    problem_by_state = list(
        Problem.objects.filter(tenant=tenant)
        .values("workflow_state__name")
        .annotate(total=Count("id"))
        .order_by("workflow_state__name")
    )
    request_by_status = list(
        ServiceRequest.objects.filter(tenant=tenant)
        .values("status")
        .annotate(total=Count("id"))
        .order_by("status")
    )
    return JsonResponse(
        {
            "summary": {
                "tenants": 1,
                "users": Employee.objects.filter(tenant=tenant).count(),
                "roles": Role.objects.filter(tenant=tenant).count(),
                "incidents": Incident.objects.filter(tenant=tenant).count(),
                "problems": Problem.objects.filter(tenant=tenant).count(),
                "service_requests": ServiceRequest.objects.filter(tenant=tenant).count(),
                "attachments": Attachment.objects.filter(tenant=tenant).count(),
            },
            "incidents_by_state": [
                {"name": row["workflow_state__name"] or "Unknown", "total": row["total"]}
                for row in incident_by_state
            ],
            "problems_by_state": [
                {"name": row["workflow_state__name"] or "Unknown", "total": row["total"]}
                for row in problem_by_state
            ],
            "requests_by_status": [
                {"name": row["status"], "total": row["total"]} for row in request_by_status
            ],
        }
    )
