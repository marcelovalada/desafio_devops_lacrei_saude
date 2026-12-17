"""URL configuration for sistema_ponto."""

from django.contrib import admin
from django.urls import include, path

from config.views import health_check

urlpatterns = [
    path("health", health_check, name="health"),
    path("api/", include("users.urls")),
    path("api/", include("work_settings.urls")),
    path("api/", include("punch_clock.urls")),
    path("api/", include("reports.urls")),
    path("admin/", admin.site.urls),
]
