from django.db import transaction
from django.utils import timezone

from accounts.models import DirectoryUser, LoginEvent
from accounts.tenant import domain_from_email, set_current_tenant, set_tenant_id


def names_from_claims(claims):
    first = str(claims.get("given_name") or "").strip()
    last = str(claims.get("family_name") or "").strip()
    if not first and not last:
        parts = str(claims.get("name") or "").split()
        first = parts[0] if parts else ""
        last = " ".join(parts[1:])
    return first[:150], last[:150]


def record_sign_in(user, claims):
    """Store the person on first sign-in and append a login-history row."""
    email = str(claims.get("email") or user.email or "").strip()
    domain = domain_from_email(email)
    subject = str(claims.get("sub") or "").strip()
    if not email or not domain or not subject:
        return None

    first_name, last_name = names_from_claims(claims)
    with transaction.atomic():
        set_current_tenant(domain)
        from tenants.models import Tenant

        tenant_id = (
            Tenant.objects.filter(email_domain=domain).values_list("id", flat=True).first()
        )
        set_tenant_id(tenant_id)
        profile, created = DirectoryUser.objects.get_or_create(
            user=user,
            defaults={
                "keycloak_sub": subject,
                "first_name": first_name,
                "last_name": last_name,
                "email": email,
                "domain": domain,
                "first_login_at": timezone.now(),
            },
        )
        if not created:
            profile.keycloak_sub = subject
            profile.first_name = first_name
            profile.last_name = last_name
            profile.email = email
            profile.domain = domain
            profile.save()

        LoginEvent.objects.create(
            directory_user=profile,
            first_name=first_name,
            last_name=last_name,
            email=email,
            domain=domain,
        )
        user.first_name = first_name
        user.last_name = last_name
        user.email = email
        user.save(update_fields=["first_name", "last_name", "email"])
    return profile
