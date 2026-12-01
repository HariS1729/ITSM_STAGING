from datetime import datetime
from pathlib import Path

from django.conf import settings
from django.db.models import Count, Q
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
from problems.models import Problem, ProblemLinkedTicket
from rbac.models import Membership, Permission, Role, RolePermission
from resources.models import RESOURCE_TYPES
from servicereqs.models import Attachment, ServiceRequest, TicketComment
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


def _person_name(person):
    if person is None:
        return ""
    return f"{person.first_name} {person.last_name}".strip() or person.email


def _employee_for_request(tenant, request):
    return Employee.objects.filter(tenant=tenant, email__iexact=request.user.email).first()


def _resolve_employee(tenant, employee_id):
    if employee_id in (None, ""):
        return None
    try:
        employee_id = int(employee_id)
    except (TypeError, ValueError):
        return None
    return Employee.objects.filter(tenant=tenant, pk=employee_id).first()


def _parse_date_only(value, field_name):
    if value in (None, ""):
        return None
    try:
        return datetime.strptime(str(value)[:10], "%Y-%m-%d").date()
    except ValueError:
        raise ValueError(f"{field_name} must be YYYY-MM-DD.")


def _parse_due_datetime(value, field_name):
    """Accept YYYY-MM-DD or ISO datetime; date-only becomes end of that day UTC."""
    if value in (None, ""):
        return None
    text = str(value).strip()
    if not text:
        return None
    try:
        if len(text) <= 10:
            day = datetime.strptime(text[:10], "%Y-%m-%d")
            return timezone.make_aware(day.replace(hour=23, minute=59, second=59))
        parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
        if timezone.is_naive(parsed):
            return timezone.make_aware(parsed)
        return parsed
    except ValueError as exc:
        raise ValueError(f"{field_name} must be YYYY-MM-DD or ISO datetime.") from exc


def _comment_payload(row):
    return {
        "id": row.id,
        "body": row.body,
        "created_by_sub": row.created_by_sub,
        "created_at": _iso(row.created_at),
    }


def _ticket_comments_for(tenant, entity_type, entity_id):
    rows = TicketComment.objects.filter(
        tenant=tenant,
        entity_type=entity_type,
        entity_id=entity_id,
    ).order_by("created_at")
    return [_comment_payload(row) for row in rows]


def _create_ticket_comment(tenant, entity_type, entity_id, body, actor):
    body = str(body or "").strip()
    if not body:
        return None
    return TicketComment.objects.create(
        tenant=tenant,
        entity_type=entity_type,
        entity_id=entity_id,
        body=body,
        created_by_sub=actor,
    )


def _problem_link_payload(row, title=""):
    return {
        "id": row.id,
        "entity_type": row.entity_type,
        "entity_id": row.entity_id,
        "title": title,
        "created_at": _iso(row.created_at),
    }


def _resolve_ticket_title(tenant, entity_type, entity_id):
    if entity_type == "incident":
        row = Incident.objects.filter(tenant=tenant, pk=entity_id).first()
        return row.title if row else ""
    if entity_type == "service_request":
        row = ServiceRequest.objects.filter(tenant=tenant, pk=entity_id).first()
        return row.title if row else ""
    return ""


def _links_for_problem(tenant, problem):
    rows = ProblemLinkedTicket.objects.filter(tenant=tenant, problem=problem).order_by(
        "-created_at"
    )
    return [
        _problem_link_payload(
            row,
            title=_resolve_ticket_title(tenant, row.entity_type, row.entity_id),
        )
        for row in rows
    ]


def _link_tickets_to_problem(tenant, problem, incident_ids, request_ids, actor):
    created = []
    for raw_id in incident_ids or []:
        try:
            entity_id = int(raw_id)
        except (TypeError, ValueError):
            continue
        if not Incident.objects.filter(tenant=tenant, pk=entity_id).exists():
            continue
        row, was_created = ProblemLinkedTicket.objects.get_or_create(
            tenant=tenant,
            problem=problem,
            entity_type="incident",
            entity_id=entity_id,
            defaults={"created_by_sub": actor},
        )
        if was_created:
            created.append(row)
    for raw_id in request_ids or []:
        try:
            entity_id = int(raw_id)
        except (TypeError, ValueError):
            continue
        if not ServiceRequest.objects.filter(tenant=tenant, pk=entity_id).exists():
            continue
        row, was_created = ProblemLinkedTicket.objects.get_or_create(
            tenant=tenant,
            problem=problem,
            entity_type="service_request",
            entity_id=entity_id,
            defaults={"created_by_sub": actor},
        )
        if was_created:
            created.append(row)
    return created


def _incident_payload(row):
    return {
        "id": row.id,
        "title": row.title,
        "description": row.description,
        "customer": row.customer.name if row.customer_id else "",
        "priority": row.priority.name if row.priority_id else "",
        "workflow_state": row.workflow_state.name if row.workflow_state_id else "",
        "assignee": _person_name(row.assignee) if row.assignee_id else "",
        "assignee_id": row.assignee_id,
        "reporter": _person_name(row.reporter) if getattr(row, "reporter_id", None) else "",
        "reporter_id": getattr(row, "reporter_id", None),
        "due_date": _iso(row.due_date),
        "is_closed": row.is_closed,
        "created_at": _iso(row.created_at),
    }


@require_http_methods(["GET", "POST"])
def api_incidents(request):
    tenant, denied = require_tenant(request)
    if denied is not None:
        return denied
    if request.method == "GET":
        rows = Incident.objects.filter(tenant=tenant).select_related(
            "customer",
            "priority",
            "workflow_state",
            "assignee",
            "reporter",
        )
        q_id = str(request.GET.get("id") or "").strip()
        q_title = str(request.GET.get("title") or "").strip()
        q_assignee = str(request.GET.get("assignee") or "").strip()
        q_reporter = str(request.GET.get("reporter") or "").strip()
        q = str(request.GET.get("q") or "").strip()
        if q_id.isdigit():
            rows = rows.filter(pk=int(q_id))
        if q_title:
            rows = rows.filter(title__icontains=q_title)
        if q_assignee:
            rows = rows.filter(
                Q(assignee__first_name__icontains=q_assignee)
                | Q(assignee__last_name__icontains=q_assignee)
                | Q(assignee__email__icontains=q_assignee)
            )
        if q_reporter:
            rows = rows.filter(
                Q(reporter__first_name__icontains=q_reporter)
                | Q(reporter__last_name__icontains=q_reporter)
                | Q(reporter__email__icontains=q_reporter)
            )
        if q:
            if q.isdigit():
                rows = rows.filter(
                    Q(pk=int(q))
                    | Q(title__icontains=q)
                    | Q(assignee__first_name__icontains=q)
                    | Q(assignee__last_name__icontains=q)
                    | Q(assignee__email__icontains=q)
                    | Q(reporter__first_name__icontains=q)
                    | Q(reporter__last_name__icontains=q)
                    | Q(reporter__email__icontains=q)
                )
            else:
                rows = rows.filter(
                    Q(title__icontains=q)
                    | Q(assignee__first_name__icontains=q)
                    | Q(assignee__last_name__icontains=q)
                    | Q(assignee__email__icontains=q)
                    | Q(reporter__first_name__icontains=q)
                    | Q(reporter__last_name__icontains=q)
                    | Q(reporter__email__icontains=q)
                )
        rows = rows.order_by("-created_at")[:200]
        return JsonResponse({"results": [_incident_payload(row) for row in rows]})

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
    assignee = _resolve_employee(tenant, data.get("assignee_id"))
    reporter = _resolve_employee(tenant, data.get("reporter_id")) or _employee_for_request(
        tenant, request
    )
    try:
        due_date = _parse_due_datetime(data.get("due_date"), "due_date")
    except ValueError as exc:
        return json_error(str(exc))
    incident = Incident.objects.create(
        tenant=tenant,
        title=title[:255],
        description=str(data.get("description") or "").strip(),
        customer=customer,
        category=category,
        sub_category=sub,
        priority=priority,
        workflow_state=workflow,
        assignee=assignee,
        reporter=reporter,
        due_date=due_date,
        created_by_sub=actor,
    )
    from incidents.models import IncidentComment

    initial_comment = str(data.get("comment") or "").strip()
    if initial_comment:
        IncidentComment.objects.create(
            tenant=tenant,
            incident=incident,
            body=initial_comment,
            created_by_sub=actor,
        )
    payload = _incident_payload(incident)
    payload["priority"] = incident.priority.name if incident.priority_id else ""
    payload["workflow_state"] = incident.workflow_state.name if incident.workflow_state_id else ""
    return JsonResponse(payload, status=201)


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
                        "target_resolution_at": _iso(row.target_resolution_at),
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
    try:
        target_resolution_at = _parse_due_datetime(
            data.get("target_resolution_at") or data.get("due_date"),
            "target_resolution_at",
        )
    except ValueError as exc:
        return json_error(str(exc))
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
        target_resolution_at=target_resolution_at,
        created_by_sub=actor,
    )
    _create_ticket_comment(
        tenant, "problem", problem.id, data.get("comment"), actor
    )
    _link_tickets_to_problem(
        tenant,
        problem,
        data.get("incident_ids") or [],
        data.get("service_request_ids") or [],
        actor,
    )
    return JsonResponse(
        {
            "id": problem.id,
            "problem_statement": problem.problem_statement,
            "description": problem.description,
            "target_resolution_at": _iso(problem.target_resolution_at),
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
    try:
        needed_by = _parse_date_only(data.get("needed_by") or data.get("due_date"), "needed_by")
    except ValueError as exc:
        return json_error(str(exc))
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
    _create_ticket_comment(
        tenant, "service_request", row.id, data.get("comment"), actor
    )
    return JsonResponse(
        {
            "id": row.id,
            "title": row.title,
            "catalog_item": row.catalog_item,
            "status": row.status,
            "needed_by": _iso(row.needed_by),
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


def _entity_exists(tenant, entity_type, entity_id):
    if entity_type == "incident":
        return Incident.objects.filter(tenant=tenant, pk=entity_id).exists()
    if entity_type == "problem":
        return Problem.objects.filter(tenant=tenant, pk=entity_id).exists()
    if entity_type == "service_request":
        return ServiceRequest.objects.filter(tenant=tenant, pk=entity_id).exists()
    return False


def _resource_payload(row):
    return {
        "id": row.id,
        "name": row.name,
        "resource_type": row.resource_type,
        "identifier": row.identifier,
        "description": row.description,
        "status": row.status,
        "created_at": _iso(row.created_at),
    }


def _link_payload(row):
    return {
        "id": row.id,
        "entity_type": row.entity_type,
        "entity_id": row.entity_id,
        "link_kind": row.link_kind,
        "resource": _resource_payload(row.resource) if row.resource_id else None,
        "other_url": row.other_url,
        "other_label": row.other_label,
        "created_at": _iso(row.created_at),
    }


def _attachment_payload(row):
    return {
        "id": row.id,
        "entity_type": row.entity_type,
        "entity_id": row.entity_id,
        "file_name": row.file_name,
        "content_type": row.content_type,
        "size_bytes": row.size_bytes,
        "created_at": _iso(row.created_at),
        "download_url": f"/api/attachments/{row.id}/download/",
    }


def _links_for(tenant, entity_type, entity_id):
    from resources.models import EntityResourceLink

    rows = (
        EntityResourceLink.objects.filter(
            tenant=tenant,
            entity_type=entity_type,
            entity_id=entity_id,
        )
        .select_related("resource")
        .order_by("-created_at")
    )
    return [_link_payload(row) for row in rows]


def _files_for(tenant, entity_type, entity_id):
    rows = Attachment.objects.filter(
        tenant=tenant,
        entity_type=entity_type,
        entity_id=entity_id,
    ).order_by("-created_at")
    return [_attachment_payload(row) for row in rows]


def _ensure_resource_permission(tenant, actor=""):
    perm, _ = Permission.objects.get_or_create(
        tenant=tenant,
        code="resources.manage",
        defaults={
            "name": "Manage tenant resources",
            "description": "Manage tenant resources",
            "created_by_sub": actor,
            "updated_at": timezone.now(),
        },
    )
    admin = Role.objects.filter(tenant=tenant, name="Admin").first()
    if admin is not None:
        RolePermission.objects.get_or_create(
            tenant=tenant,
            role=admin,
            permission=perm,
            defaults={"created_by_sub": actor},
        )
    agent = Role.objects.filter(tenant=tenant, name="Agent").first()
    if agent is not None:
        RolePermission.objects.get_or_create(
            tenant=tenant,
            role=agent,
            permission=perm,
            defaults={"created_by_sub": actor},
        )


@require_http_methods(["GET", "POST"])
def api_resources(request):
    from resources.models import Resource

    tenant, denied = require_tenant(request)
    if denied is not None:
        return denied
    _ensure_resource_permission(tenant, actor=actor_sub(request))
    if request.method == "GET":
        rows = Resource.objects.filter(tenant=tenant).order_by("name")
        return JsonResponse({"results": [_resource_payload(row) for row in rows]})

    denied = require_permission(request, tenant, "resources.manage")
    if denied is not None:
        return denied
    try:
        data = read_json(request)
    except ValueError as exc:
        return json_error(str(exc))
    name = str(data.get("name") or "").strip()
    if not name:
        return json_error("Resource name is required.")
    resource_type = str(data.get("resource_type") or "").strip().lower()[:100]
    if resource_type and resource_type not in RESOURCE_TYPES:
        return json_error("resource_type must be hardware or software.")
    actor = actor_sub(request)
    row = Resource.objects.create(
        tenant=tenant,
        name=name[:255],
        resource_type=resource_type,
        identifier=str(data.get("identifier") or "").strip()[:150],
        description=str(data.get("description") or "").strip(),
        status=str(data.get("status") or "active"),
        created_by_sub=actor,
        updated_at=timezone.now(),
    )
    return JsonResponse(_resource_payload(row), status=201)


@require_http_methods(["GET", "POST"])
def api_entity_resource_links(request):
    from resources.models import EntityResourceLink, Resource

    tenant, denied = require_tenant(request)
    if denied is not None:
        return denied
    if request.method == "GET":
        entity_type = request.GET.get("entity_type", "").strip()
        entity_id = request.GET.get("entity_id", "").strip()
        rows = EntityResourceLink.objects.filter(tenant=tenant).select_related("resource")
        if entity_type:
            rows = rows.filter(entity_type=entity_type)
        if entity_id.isdigit():
            rows = rows.filter(entity_id=int(entity_id))
        return JsonResponse(
            {"results": [_link_payload(row) for row in rows.order_by("-created_at")[:200]]}
        )

    codes = permission_codes(request, tenant)
    if not codes.intersection({
        "resources.manage",
        "incidents.manage",
        "problems.manage",
        "requests.manage",
        "tenants.manage",
    }):
        return json_error("You do not have permission for this action.", 403)
    try:
        data = read_json(request)
    except ValueError as exc:
        return json_error(str(exc))
    entity_type = str(data.get("entity_type") or "").strip()
    entity_id = data.get("entity_id")
    link_kind = str(data.get("link_kind") or "resource").strip()
    if entity_type not in {"incident", "problem", "service_request"}:
        return json_error("entity_type must be incident, problem, or service_request.")
    try:
        entity_id = int(entity_id)
    except (TypeError, ValueError):
        return json_error("entity_id must be an integer.")
    if not _entity_exists(tenant, entity_type, entity_id):
        return json_error("Target record not found.", 404)

    actor = actor_sub(request)
    if link_kind == "resource":
        try:
            resource_id = int(data.get("resource_id"))
        except (TypeError, ValueError):
            return json_error("resource_id is required for resource links.")
        resource = Resource.objects.filter(tenant=tenant, pk=resource_id).first()
        if resource is None:
            return json_error("Resource not found.", 404)
        row = EntityResourceLink.objects.create(
            tenant=tenant,
            entity_type=entity_type,
            entity_id=entity_id,
            link_kind="resource",
            resource=resource,
            created_by_sub=actor,
        )
    elif link_kind == "other":
        other_url = str(data.get("other_url") or "").strip()
        if not other_url:
            return json_error("other_url is required for Others links.")
        row = EntityResourceLink.objects.create(
            tenant=tenant,
            entity_type=entity_type,
            entity_id=entity_id,
            link_kind="other",
            other_url=other_url[:1024],
            other_label=str(data.get("other_label") or "").strip()[:255],
            created_by_sub=actor,
        )
    else:
        return json_error("link_kind must be resource or other.")
    return JsonResponse(_link_payload(row), status=201)


@require_http_methods(["GET"])
def api_incident_detail(request, incident_id):
    from incidents.models import IncidentComment

    tenant, denied = require_tenant(request)
    if denied is not None:
        return denied
    row = (
        Incident.objects.filter(tenant=tenant, pk=incident_id)
        .select_related("customer", "priority", "workflow_state", "assignee", "reporter")
        .first()
    )
    if row is None:
        return json_error("Incident not found.", 404)
    comments = IncidentComment.objects.filter(tenant=tenant, incident=row).order_by("created_at")
    payload = _incident_payload(row)
    payload.update(
        {
            "comments": [
                {
                    "id": comment.id,
                    "body": comment.body,
                    "created_by_sub": comment.created_by_sub,
                    "created_at": _iso(comment.created_at),
                }
                for comment in comments
            ],
            "resources": _links_for(tenant, "incident", row.id),
            "attachments": _files_for(tenant, "incident", row.id),
        }
    )
    return JsonResponse(payload)


@require_http_methods(["POST"])
def api_incident_comments(request, incident_id):
    from incidents.models import IncidentComment

    tenant, denied = require_tenant(request)
    if denied is not None:
        return denied
    denied = require_permission(request, tenant, "incidents.manage")
    if denied is not None:
        return denied
    incident = Incident.objects.filter(tenant=tenant, pk=incident_id).first()
    if incident is None:
        return json_error("Incident not found.", 404)
    try:
        data = read_json(request)
    except ValueError as exc:
        return json_error(str(exc))
    body = str(data.get("body") or "").strip()
    if not body:
        return json_error("Comment body is required.")
    comment = IncidentComment.objects.create(
        tenant=tenant,
        incident=incident,
        body=body,
        created_by_sub=actor_sub(request),
    )
    return JsonResponse(
        {
            "id": comment.id,
            "body": comment.body,
            "created_by_sub": comment.created_by_sub,
            "created_at": _iso(comment.created_at),
        },
        status=201,
    )


@require_http_methods(["GET"])
def api_problem_detail(request, problem_id):
    tenant, denied = require_tenant(request)
    if denied is not None:
        return denied
    row = (
        Problem.objects.filter(tenant=tenant, pk=problem_id)
        .select_related("priority", "workflow_state")
        .first()
    )
    if row is None:
        return json_error("Problem not found.", 404)
    return JsonResponse(
        {
            "id": row.id,
            "problem_statement": row.problem_statement,
            "description": row.description,
            "priority": row.priority.name if row.priority_id else "",
            "workflow_state": row.workflow_state.name if row.workflow_state_id else "",
            "target_resolution_at": _iso(row.target_resolution_at),
            "created_at": _iso(row.created_at),
            "comments": _ticket_comments_for(tenant, "problem", row.id),
            "linked_tickets": _links_for_problem(tenant, row),
            "resources": _links_for(tenant, "problem", row.id),
            "attachments": _files_for(tenant, "problem", row.id),
        }
    )


@require_http_methods(["GET", "POST"])
def api_problem_links(request, problem_id):
    tenant, denied = require_tenant(request)
    if denied is not None:
        return denied
    problem = Problem.objects.filter(tenant=tenant, pk=problem_id).first()
    if problem is None:
        return json_error("Problem not found.", 404)
    if request.method == "GET":
        return JsonResponse({"results": _links_for_problem(tenant, problem)})

    denied = require_permission(request, tenant, "problems.manage")
    if denied is not None:
        return denied
    try:
        data = read_json(request)
    except ValueError as exc:
        return json_error(str(exc))
    entity_type = str(data.get("entity_type") or "").strip()
    if entity_type not in {"incident", "service_request"}:
        return json_error("entity_type must be incident or service_request.")
    try:
        entity_id = int(data.get("entity_id"))
    except (TypeError, ValueError):
        return json_error("entity_id is required.")
    if not _entity_exists(tenant, entity_type, entity_id):
        return json_error("Linked ticket not found.", 404)
    actor = actor_sub(request)
    row, _ = ProblemLinkedTicket.objects.get_or_create(
        tenant=tenant,
        problem=problem,
        entity_type=entity_type,
        entity_id=entity_id,
        defaults={"created_by_sub": actor},
    )
    return JsonResponse(
        _problem_link_payload(
            row,
            title=_resolve_ticket_title(tenant, entity_type, entity_id),
        ),
        status=201,
    )


@require_http_methods(["POST"])
def api_problem_comments(request, problem_id):
    tenant, denied = require_tenant(request)
    if denied is not None:
        return denied
    denied = require_permission(request, tenant, "problems.manage")
    if denied is not None:
        return denied
    problem = Problem.objects.filter(tenant=tenant, pk=problem_id).first()
    if problem is None:
        return json_error("Problem not found.", 404)
    try:
        data = read_json(request)
    except ValueError as exc:
        return json_error(str(exc))
    comment = _create_ticket_comment(
        tenant, "problem", problem.id, data.get("body"), actor_sub(request)
    )
    if comment is None:
        return json_error("Comment body is required.")
    return JsonResponse(_comment_payload(comment), status=201)


@require_http_methods(["GET"])
def api_service_request_detail(request, request_id):
    tenant, denied = require_tenant(request)
    if denied is not None:
        return denied
    row = ServiceRequest.objects.filter(tenant=tenant, pk=request_id).first()
    if row is None:
        return json_error("Service request not found.", 404)
    return JsonResponse(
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
            "comments": _ticket_comments_for(tenant, "service_request", row.id),
            "resources": _links_for(tenant, "service_request", row.id),
            "attachments": _files_for(tenant, "service_request", row.id),
        }
    )


@require_http_methods(["POST"])
def api_service_request_comments(request, request_id):
    tenant, denied = require_tenant(request)
    if denied is not None:
        return denied
    denied = require_permission(request, tenant, "requests.manage")
    if denied is not None:
        return denied
    row = ServiceRequest.objects.filter(tenant=tenant, pk=request_id).first()
    if row is None:
        return json_error("Service request not found.", 404)
    try:
        data = read_json(request)
    except ValueError as exc:
        return json_error(str(exc))
    comment = _create_ticket_comment(
        tenant, "service_request", row.id, data.get("body"), actor_sub(request)
    )
    if comment is None:
        return json_error("Comment body is required.")
    return JsonResponse(_comment_payload(comment), status=201)
