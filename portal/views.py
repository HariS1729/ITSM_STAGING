from django.shortcuts import render


def app_home(request):
    return render(request, "portal/app.html", {"page": "home"})


def page(request, page_name):
    allowed = {
        "tenants",
        "users",
        "roles",
        "resources",
        "incidents",
        "problems",
        "service-requests",
        "attachments",
        "reports",
    }
    if page_name not in allowed:
        page_name = "home"
    return render(request, "portal/app.html", {"page": page_name})
