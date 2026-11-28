import json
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
    return (
        "https://auth-stage.tvhsoftwaresolutions.com/realms/ITSM_STAGE/protocol/openid-connect/logout"
        "?client_id=itsm-django"
        "&post_logout_redirect_uri=https://itsm-stage.tvhsoftwaresolutions.com/"
    )
