from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

from accounts import views as account_views
from portal import api as portal_api
from portal import views as portal_views

urlpatterns = [
    path("admin/", admin.site.urls),
    path("oidc/", include("mozilla_django_oidc.urls")),
    path("", account_views.home, name="home"),
    path("login-preview/", account_views.login_preview, name="login_preview"),
    path(
        "login-preview/assets/<path:asset_path>",
        account_views.login_preview_asset,
        name="login_preview_asset",
    ),
    path("details/", account_views.details, name="details"),
    path("login-history/", account_views.login_history, name="login_history"),
    path("secure/", account_views.secure, name="secure"),
    path("app/", portal_views.app_home, name="app_home"),
    path("app/<slug:page_name>/", portal_views.page, name="app_page"),
    path("api/me/", account_views.api_me, name="api_me"),
    path("api/login-history/", account_views.api_login_history, name="api_login_history"),
    path("api/claims/", account_views.api_claims, name="api_claims"),
    path("api/session/", portal_api.api_session, name="api_session"),
    path("api/tenants/", portal_api.api_tenants, name="api_tenants"),
    path("api/users/", portal_api.api_users, name="api_users"),
    path("api/roles/", portal_api.api_roles, name="api_roles"),
    path("api/permissions/", portal_api.api_permissions, name="api_permissions"),
    path("api/incidents/", portal_api.api_incidents, name="api_incidents"),
    path(
        "api/incidents/<int:incident_id>/",
        portal_api.api_incident_detail,
        name="api_incident_detail",
    ),
    path(
        "api/incidents/<int:incident_id>/comments/",
        portal_api.api_incident_comments,
        name="api_incident_comments",
    ),
    path("api/problems/", portal_api.api_problems, name="api_problems"),
    path(
        "api/problems/<int:problem_id>/",
        portal_api.api_problem_detail,
        name="api_problem_detail",
    ),
    path(
        "api/problems/<int:problem_id>/comments/",
        portal_api.api_problem_comments,
        name="api_problem_comments",
    ),
    path(
        "api/problems/<int:problem_id>/links/",
        portal_api.api_problem_links,
        name="api_problem_links",
    ),
    path("api/service-requests/", portal_api.api_service_requests, name="api_service_requests"),
    path(
        "api/service-requests/<int:request_id>/",
        portal_api.api_service_request_detail,
        name="api_service_request_detail",
    ),
    path(
        "api/service-requests/<int:request_id>/comments/",
        portal_api.api_service_request_comments,
        name="api_service_request_comments",
    ),
    path("api/resources/", portal_api.api_resources, name="api_resources"),
    path(
        "api/resource-links/",
        portal_api.api_entity_resource_links,
        name="api_resource_links",
    ),
    path("api/attachments/", portal_api.api_attachments, name="api_attachments"),
    path(
        "api/attachments/<int:attachment_id>/download/",
        portal_api.api_attachment_download,
        name="api_attachment_download",
    ),
    path("api/reports/", portal_api.api_reports, name="api_reports"),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
