import json
from pathlib import Path

from django.http import FileResponse, Http404, JsonResponse
from django.shortcuts import render
from django.contrib.auth.decorators import login_required

from accounts.models import DirectoryUser, LoginEvent

THEME_RESOURCES = (
    Path(__file__).resolve().parents[1]
    / "keycloak"
    / "themes"
    / "prosecure"
    / "login"
    / "resources"
)


def _json_unauthorized():
    return JsonResponse({"detail": "Authentication required."}, status=401)


def _require_api_user(request):
    if not request.user.is_authenticated:
        return _json_unauthorized()
    return None


def _profile_payload(profile):
    return {
        "first_name": profile.first_name,
        "last_name": profile.last_name,
        "email": profile.email,
        "domain": profile.domain,
        "first_login_at": profile.first_login_at.isoformat(),
    }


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


def details(request):
    return render(request, "details.html")


def login_history(request):
    return render(request, "login_history.html")


def api_me(request):
    denied = _require_api_user(request)
    if denied is not None:
        return denied
    profile = DirectoryUser.objects.filter(user=request.user).first()
    if profile is None:
        return JsonResponse(
            {"detail": "No sign-in record yet. Sign out and sign in again."},
            status=404,
        )
    return JsonResponse(_profile_payload(profile))


def api_login_history(request):
    denied = _require_api_user(request)
    if denied is not None:
        return denied
    events = LoginEvent.objects.order_by("-logged_in_at")[:100]
    return JsonResponse(
        {
            "results": [
                {
                    "first_name": event.first_name,
                    "last_name": event.last_name,
                    "email": event.email,
                    "domain": event.domain,
                    "logged_in_at": event.logged_in_at.isoformat(),
                }
                for event in events
            ]
        }
    )


def api_claims(request):
    denied = _require_api_user(request)
    if denied is not None:
        return denied
    claims = request.session.get("keycloak_claims") or {}
    rows = [
        {
            "claim": key,
            "value": json.dumps(claims[key], indent=2)
            if isinstance(claims[key], (dict, list))
            else "" if claims[key] is None else str(claims[key]),
        }
        for key in sorted(claims)
    ]
    return JsonResponse(
        {
            "claims": rows,
            "id_token": request.session.get("oidc_id_token", ""),
        }
    )


@login_required
def secure(request):
    return render(request, "secure.html")
