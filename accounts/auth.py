import json
from urllib.parse import urlencode

from mozilla_django_oidc.auth import OIDCAuthenticationBackend


class KeycloakBackend(OIDCAuthenticationBackend):
    def get_userinfo(self, access_token, id_token, payload):
        info = super().get_userinfo(access_token, id_token, payload)
        print("\n=== KEYCLOAK CLAIMS ===")
        print(json.dumps(info, indent=2))
        request = getattr(self, "request", None)
        if request is not None:
            request.session["keycloak_claims"] = json.loads(json.dumps(info))
        return info


def keycloak_logout(request):
    params = {
        "client_id": "ITSM-STAGE-DJANGO",
        "post_logout_redirect_uri": "https://itsm-stage.tvhsoftwaresolutions.com/",
    }
    id_token = request.session.get("oidc_id_token")
    if id_token:
        params["id_token_hint"] = id_token
    return (
        "https://auth-stage.tvhsoftwaresolutions.com/realms/ITSM_STAGE/protocol/openid-connect/logout?"
        + urlencode(params)
    )
