from django.db import transaction

from accounts.tenant import domain_from_email, set_current_tenant, set_tenant_id


class TenantRLSMiddleware:
    """Open a transaction and set the tenant before a signed-in view runs."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        user = getattr(request, "user", None)
        if user is None or not user.is_authenticated:
            return self.get_response(request)
        with transaction.atomic():
            domain = domain_from_email(user.email)
            set_current_tenant(domain)
            set_tenant_id(_tenant_id_for_domain(domain))
            return self.get_response(request)


def _tenant_id_for_domain(domain):
    if not domain:
        return ""
    from tenants.models import Tenant

    return Tenant.objects.filter(email_domain=domain).values_list("id", flat=True).first()
