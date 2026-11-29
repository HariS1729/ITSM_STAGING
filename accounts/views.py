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


def home(request):
    return render(request, "home.html")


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
        },
    )


@login_required
def secure(request):
    return render(request, "secure.html")
