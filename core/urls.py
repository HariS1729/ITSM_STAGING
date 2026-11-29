from django.contrib import admin
from django.urls import path, include
from accounts import views

urlpatterns = [
    path("admin/", admin.site.urls),
    path("oidc/", include("mozilla_django_oidc.urls")),
    path("", views.home, name="home"),
    path("login-preview/", views.login_preview, name="login_preview"),
    path("login-preview/assets/<path:asset_path>", views.login_preview_asset, name="login_preview_asset"),
    path("details/", views.details, name="details"),
    path("login-history/", views.login_history, name="login_history"),
    path("api/me/", views.api_me, name="api_me"),
    path("api/login-history/", views.api_login_history, name="api_login_history"),
    path("api/claims/", views.api_claims, name="api_claims"),
    path("secure/", views.secure, name="secure"),
]
