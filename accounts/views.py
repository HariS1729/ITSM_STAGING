import base64
import json
from pathlib import Path

from django.http import FileResponse, Http404
from django.shortcuts import render
from django.contrib.auth.decorators import login_required

THEME_RESOURCES = (
    Path(__file__).resolve().parents[1]
    / "keycloak"
    / "themes"
    / "prosecure"
    / "login"
    / "resources"
)


def _id_token_claims(token):
    if not isinstance(token, str) or token.count(".") != 2:
        return {}
    payload = token.split(".")[1]
    padding = "=" * (-len(payload) % 4)
    try:
        raw = base64.urlsafe_b64decode(payload + padding)
        data = json.loads(raw)
    except (ValueError, json.JSONDecodeError):
        return {}
    return data if isinstance(data, dict) else {}


def _organization_names(organization):
    if isinstance(organization, dict):
        return [str(name) for name in organization]
    if isinstance(organization, list):
        return [str(name) for name in organization if name]
    if isinstance(organization, str) and organization:
        return [organization]
    return []


def sign_in_identity(request):
    claims = request.session.get("keycloak_claims") or {}
    token_claims = _id_token_claims(request.session.get("oidc_id_token", ""))
    email = claims.get("email") or token_claims.get("email") or ""
    domain = email.rsplit("@", 1)[-1] if isinstance(email, str) and "@" in email else ""
    organization = claims.get("organization")
    if organization is None:
        organization = token_claims.get("organization")
    return {
        "domain": domain,
        "tenants": _organization_names(organization),
    }


def home(request):
    return render(request, "home.html", sign_in_identity(request))


def login_preview(request):
    return render(request, "login_preview.html")


def login_preview_asset(request, asset_path):
    root = THEME_RESOURCES.resolve()
    asset = (root / asset_path).resolve()
    if not str(asset).startswith(str(root)) or not asset.is_file():
        raise Http404
    return FileResponse(asset.open("rb"))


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
            **sign_in_identity(request),
        },
    )


@login_required
def secure(request):
    return render(request, "secure.html")
