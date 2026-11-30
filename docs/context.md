# Keycloak login context

This application is a login spike. It proves Django can sign a user in through Keycloak and print the claims. Tenant models, row-level security, and product APIs are not in this project yet.

Source guide: `/home/ia-372/Documents/keycloak-django-login-test.md`.

```
User → Django (https://itsm-stage.tvhsoftwaresolutions.com, port 8000 behind nginx)
     → Keycloak (https://auth-stage.tvhsoftwaresolutions.com, realm ITSM_STAGE)
     → identity provider, when one is configured → Keycloak → Django
```

The public site is HTTPS on port 443. nginx must forward to the Django process on port 8000 and set `X-Forwarded-Proto: https`. Keycloak builds the issuer from the host the browser used.

## What is already configured

| Item | Value |
|---|---|
| Django project | `/home/ia-372/projects/_projects/ITSM_APPICATIONSTAGING` |
| Project package | `core` |
| App | `accounts` |
| Django | 5.2.19 |
| OIDC library | mozilla-django-oidc 5.0.2 |
| Django listen port | `8000` |
| Public host | `https://itsm-stage.tvhsoftwaresolutions.com` (port 443) |
| Keycloak | `https://auth-stage.tvhsoftwaresolutions.com` |
| Realm | `ITSM_STAGE` |
| Client | `itsm-django`, confidential, standard flow on, direct access grants off |
| Redirect URI | `https://itsm-stage.tvhsoftwaresolutions.com/oidc/callback/` |
| Post-logout URI | `https://itsm-stage.tvhsoftwaresolutions.com/` |
| Web origin | `https://itsm-stage.tvhsoftwaresolutions.com` |
| PKCE | S256 (`OIDC_USE_PKCE = True`) |
| Scopes | `openid email profile`. The client’s default scopes include `email` and `profile`. |
| Client secret | `.env` key `OIDC_CLIENT_SECRET`. `core/settings.py` loads `.env` without overriding a variable already exported. The file is gitignored. |

`accounts.auth.KeycloakBackend` calls Keycloak userinfo and prints the JSON claims in the `runserver` terminal. `accounts.auth.keycloak_logout` sends the browser to the realm logout endpoint.

Routes:

- `GET /` home. Shows the signed-in email, or a Sign in link.
- `GET /secure/` requires a session. An anonymous request goes to Keycloak.
- `/oidc/` is `mozilla_django_oidc` (authenticate, callback, logout).
- `/admin/` is Django admin. The only authentication backend is Keycloak, so a local password does not sign anyone in.

## What was verified

Earlier checks used local Keycloak on port 8080 and `runserver` on port 8000. Those checks are not a sign-in against `ITSM_STAGE`.

The staging authorize URL must use client `itsm-django`, redirect `https://itsm-stage.tvhsoftwaresolutions.com/oidc/callback/`, scopes `openid email profile`, and PKCE S256.

## Schema apps

The revised workbook tables live in Django apps `tenants`, `directory`, `customers`, `projects`, `workflows`, `incidents`, `problems`, `changes`, and `activity`. Keycloak replaces workbook `app_role`, `app_user`, and `login_audit`. Mapping and RLS rules: `.cursor/docs/schema-django-mapping.md`.

## Not done yet

1. Deploy the schema migrations and RLS policies to the staging Django process.
2. Upsert `directory.Employee` from Keycloak claims on each sign-in.
3. Expose business-table APIs; keep front-end data loading on APIs only.
4. Map Keycloak organization aliases to `tenant.code` when more than email domain is required.

## Run

```bash
cd /home/ia-372/projects/_projects/ITSM_APPICATIONSTAGING
source venv/bin/activate
python manage.py runserver 0.0.0.0:8000
```

nginx serves `https://itsm-stage.tvhsoftwaresolutions.com` and proxies to port 8000. The secret is read from `.env`.

## Keep in mind

- Do not commit `.env`, `db.sqlite3`, or the client secret.
- The redirect URI must stay `https://itsm-stage.tvhsoftwaresolutions.com/oidc/callback/` including the trailing slash.
- If userinfo has no `email`, the login redirect loops. Keep the `email` scope.
- Signature checks expect RS256.
- This project is not the Servora schema in `ITSM_application`. Do not copy `tenant_mgmt` or `user_mgmt` from that repository into this one.
