# ITSM revised schema → Django apps

Source workbook:

`/home/ia-372/projects/_projects/ITSM_application/schema/ITSM_application_revised_table_structures_v1.xlsx`

This staging app maps that workbook into Django models under PostgreSQL. Login and roles stay in Keycloak. Django stores tenants, directory people, customers, projects, tickets, and audit rows.

## Architecture

```
Browser
  → Django (itsm-stage, port 8000)
  → Keycloak ITSM_STAGE (sign-in, organizations, roles)
  → PostgreSQL itsm_staging
       tenant + tenant-owned tables with FORCE ROW LEVEL SECURITY
```

Tenant resolution for a signed-in request:

1. Read the email domain from the Keycloak user (`user@tvhsoftwaresolutions.com` → `tvhsoftwaresolutions.com`).
2. Set `app.current_tenant` to that domain (used by `accounts_*` login tables and by `tenant` lookup).
3. Resolve `tenant.id` where `tenant.email_domain` matches.
4. Set `app.tenant_id` to that id (used by every business table policy).

Middleware: `accounts.middleware.TenantRLSMiddleware`.

## Django apps

| App | Workbook module | Models / tables |
|---|---|---|
| `tenants` | Tenant | `Tenant` → `tenant` |
| `directory` | Identity (HR only) | `Employee` → `employee` |
| `customers` | Customer / service / asset | `Customer`, `Service`, `CustomerService`, `CustomerContract`, `Asset` |
| `projects` | Project / task | `Project`, `Task`, `TaskUpdate` |
| `workflows` | Lookups / workflows | Incident / problem / change workflow, category, priority, type, risk, closure |
| `incidents` | Incident | `Incident`, `IncidentComment`, `IncidentAttachment`, `IncidentRfc`, `IncidentAsset` |
| `problems` | Problem | `Problem` |
| `changes` | RFC / change | `Rfc`, `RfcCabSchedule`, `RfcImplementationLog`, `RfcReviewClose`, `RfcLinkedAsset` |
| `activity` | Audit | `AuditLog` → `audit_log` |
| `accounts` | Login spike (not in workbook) | `DirectoryUser`, `LoginEvent` for Keycloak sign-in history |

Shared abstracts in `tenants.models`:

- `TenantOwned` — `tenant`, `created_at`, `updated_at`, `created_by_sub`, `updated_by_sub`
- `TenantEvent` — append-only `tenant`, `created_at`, `created_by_sub`

Actors are Keycloak subjects (`…_sub`), not foreign keys to a local login table.

## Keycloak owns these workbook tables

Do **not** create Django models for:

| Workbook table | Why it is omitted |
|---|---|
| `app_role` | Client / realm roles live in Keycloak (`ITSM-STAGE-DJANGO`). |
| `app_user` | Passwords and usernames live in Keycloak. Django uses `django.contrib.auth.User` only as the OIDC local mirror, linked by email / `sub`. |
| `login_audit` | Replaced by `accounts.LoginEvent` + Keycloak session. No local `password_hash` or `app_user_id`. |

Workbook columns that pointed at `app_user` are remapped:

| Workbook idea | Django mapping |
|---|---|
| `created_by` / `updated_by` → `app_user` | `created_by_sub` / `updated_by_sub` (Keycloak `sub`) |
| `project.project_manager_id` → `app_user` | `Employee` |
| `task.assignee_id` / `reporter_id` → `app_user` | `Employee` |
| `incident.assignee_id` → `app_user` | `Employee` |
| `problem.approver_id` → `app_user` | `Employee` |
| RFC requestor / change manager / implementor → `app_user` | `Employee` |
| `*_workflow_approver.user_id` → `app_user` | `Employee` |
| `audit_log.actor_id` → `app_user` | `Employee` (nullable) |

## Django additions for Keycloak

| Field / table | Purpose |
|---|---|
| `tenant.email_domain` | Unique domain Keycloak organizations use to pick the tenant. Not in the workbook root columns; required here. |
| `employee.keycloak_sub` | Stable Keycloak subject for the directory person. |
| `accounts_directory_user` | First-login profile from OIDC claims (name, email, domain, first login). |
| `accounts_login_event` | Every successful OIDC sign-in. Domain-scoped RLS via `app.current_tenant`. |

## Multi-tenancy rules (from workbook `00_template`)

1. A row in tenant A must not reference a row that belongs to tenant B.
2. Children carry `tenant_id` and reference `tenant(id)`.
3. Tenant-owned uniqueness is `(tenant_id, id)` in Postgres terms. Django keeps a surrogate `id` PK and adds `UniqueConstraint(tenant, id)`.
4. Mapping tables use uniqueness on `(tenant, left, right)` (for example `customer_service`, `incident_rfc`).
5. Every business table has `ENABLE ROW LEVEL SECURITY` and `FORCE ROW LEVEL SECURITY`.
6. Policy for owned tables: `tenant_id::text = current_setting('app.tenant_id', true)`.
7. Policy for `tenant`: match `email_domain` to `app.current_tenant` or `id` to `app.tenant_id`.

## Composite foreign keys

The workbook uses `FOREIGN KEY (tenant_id, resource_id) REFERENCES parent (tenant_id, id)`. Django’s ORM does not declare composite FKs. Models use a normal FK to the parent row plus the shared `tenant` FK. Application code and future DB constraints must keep `child.tenant_id = parent.tenant_id`. Do not rely on the ORM alone for cross-tenant reference checks.

## RLS session variables

| Setting | Type | Set by | Used by |
|---|---|---|---|
| `app.current_tenant` | email domain string | middleware / sign-in | `tenant` lookup, `accounts_*` policies |
| `app.tenant_id` | tenant primary key as text | middleware after lookup | all `tenant_id` policies |

Both are transaction-local (`set_config(..., true)`).

## Portal workspace

HTML shell at `/app/` loads data only through APIs:

| Area | Page | API |
|---|---|---|
| Session | `/app/` | `GET /api/session/` |
| Tenants | `/app/tenants/` | `GET|POST /api/tenants/` |
| Users | `/app/users/` | `GET|POST /api/users/` |
| Roles | `/app/roles/` | `GET|POST /api/roles/`, `GET /api/permissions/` |
| Incidents | `/app/incidents/` | `GET|POST /api/incidents/` |
| Problems | `/app/problems/` | `GET|POST /api/problems/` |
| Service requests | `/app/service-requests/` | `GET|POST /api/service-requests/` |
| Attachments | `/app/attachments/` | `GET|POST /api/attachments/` |
| Reports | `/app/reports/` | `GET /api/reports/` |

Apps `rbac` and `servicereqs` add `app_role` / permissions / memberships (no passwords) and `service_request` / `attachment`. Login remains Keycloak-only.

## What is not built yet

- Automatic `Employee` upsert on every Keycloak login (tenant create seeds the signed-in admin).
- Organization claim → tenant code mapping beyond email domain.
- Full composite DB foreign keys; keep `child.tenant_id = parent.tenant_id` in APIs.

## Migrations

1. App `0001_initial` migrations create the tables.
2. `tenants.0002_row_level_security` enables FORCE RLS on `tenant` and all owned tables listed in `tenants.rls`.
3. `accounts.0002_row_level_security` keeps domain RLS on the login spike tables.

## Source of truth

- Columns and checks: workbook sheets `01_tables`, `02_columns`, `03_foreign_keys`, `04_indexes`.
- Auth and IdP: `.cursor/rules/keycloak-login.mdc` and `docs/context.md`.
- Model placement: `.cursor/rules/schema-models.mdc`.
