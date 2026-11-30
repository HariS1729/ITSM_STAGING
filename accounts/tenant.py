from django.db import connection


def domain_from_email(email):
    if not isinstance(email, str) or "@" not in email:
        return ""
    return email.rsplit("@", 1)[-1].strip().lower()


def set_tenant_id(tenant_id):
    """Limit business tables to one tenant primary key for this transaction."""
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT set_config('app.tenant_id', %s, true)",
            ["" if tenant_id in (None, "") else str(tenant_id)],
        )


def set_current_tenant(domain):
    """Limit later SQL in this transaction to one email domain.

    Call this inside transaction.atomic(). The setting ends when that
    transaction ends, so a pooled connection cannot keep the previous tenant.
    """
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT set_config('app.current_tenant', %s, true)",
            [domain or ""],
        )
