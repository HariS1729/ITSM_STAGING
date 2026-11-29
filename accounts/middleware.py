from django.db import transaction

from accounts.tenant import domain_from_email, set_current_tenant


class TenantRLSMiddleware:
    """Open a transaction and set the tenant before a signed-in view runs."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        user = getattr(request, "user", None)
        if user is None or not user.is_authenticated:
            return self.get_response(request)
        with transaction.atomic():
            set_current_tenant(domain_from_email(user.email))
            return self.get_response(request)
