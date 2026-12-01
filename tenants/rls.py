"""Postgres row-level security for the revised ITSM schema tables."""

# Root table. Select is allowed by email domain so middleware can resolve the id.
TENANT_ROOT_TABLE = "tenant"

# Every tenant-owned business table. Policies match app.tenant_id.
TENANT_OWNED_TABLES = (
    "employee",
    "customer",
    "service",
    "customer_service",
    "customer_contract",
    "asset",
    "project",
    "task",
    "task_update",
    "incident_workflow",
    "incident_workflow_approver",
    "incident_category",
    "incident_sub_category",
    "incident_priority",
    "problem_workflow",
    "problem_workflow_approver",
    "change_workflow",
    "change_workflow_approver",
    "change_type",
    "change_risk_level",
    "change_closure_code",
    "incident",
    "incident_comment",
    "incident_attachment",
    "incident_rfc",
    "incident_asset",
    "problem",
    "problem_linked_ticket",
    "rfc",
    "rfc_cab_schedule",
    "rfc_implementation_log",
    "rfc_review_close",
    "rfc_linked_asset",
    "audit_log",
    "app_permission",
    "app_role",
    "app_role_permission",
    "app_membership",
    "service_request",
    "attachment",
    "ticket_comment",
    "resource",
    "entity_resource_link",
)


def enable_statements():
    statements = [
        f"ALTER TABLE {TENANT_ROOT_TABLE} ENABLE ROW LEVEL SECURITY",
        f"ALTER TABLE {TENANT_ROOT_TABLE} FORCE ROW LEVEL SECURITY",
        f"""
        CREATE POLICY tenant_isolation ON {TENANT_ROOT_TABLE}
        FOR ALL
        USING (
            email_domain = current_setting('app.current_tenant', true)
            OR id::text = current_setting('app.tenant_id', true)
        )
        WITH CHECK (
            email_domain = current_setting('app.current_tenant', true)
            OR id::text = current_setting('app.tenant_id', true)
        )
        """,
    ]
    for table in TENANT_OWNED_TABLES:
        statements.extend(
            [
                f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY",
                f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY",
                f"""
                CREATE POLICY tenant_isolation ON {table}
                FOR ALL
                USING (tenant_id::text = current_setting('app.tenant_id', true))
                WITH CHECK (tenant_id::text = current_setting('app.tenant_id', true))
                """,
            ]
        )
    return statements


def disable_statements():
    statements = []
    for table in (TENANT_ROOT_TABLE, *TENANT_OWNED_TABLES):
        statements.extend(
            [
                f"DROP POLICY IF EXISTS tenant_isolation ON {table}",
                f"ALTER TABLE {table} NO FORCE ROW LEVEL SECURITY",
                f"ALTER TABLE {table} DISABLE ROW LEVEL SECURITY",
            ]
        )
    return statements
