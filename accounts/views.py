import json

from django.shortcuts import render
from django.contrib.auth.decorators import login_required


def home(request):
    return render(request, "home.html")


def _claim_text(value):
    if isinstance(value, (dict, list)):
        return json.dumps(value, indent=2)
    return "" if value is None else str(value)


@login_required
def details(request):
    claims = request.session.get("keycloak_claims") or {}
    rows = [
        (key, _claim_text(claims[key]))
        for key in sorted(claims)
    ]
    return render(
        request,
        "details.html",
        {
            "rows": rows,
            "id_token": request.session.get("oidc_id_token", ""),
        },
    )


@login_required
def secure(request):
    return render(request, "secure.html")
