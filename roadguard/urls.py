"""Application URL routing."""
from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", include("accounts.urls")),
    path("violations/", include("violations.urls")),
]

# Django uses these custom pages when DEBUG=False.
handler404 = "roadguard.error_views.page_not_found"
handler500 = "roadguard.error_views.server_error"
