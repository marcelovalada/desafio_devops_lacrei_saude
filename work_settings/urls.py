"""URL routes for the work_settings app."""

from django.urls import path

from work_settings.views import WorkSettingsView

urlpatterns = [
    path("admin/settings", WorkSettingsView.as_view(), name="admin-settings"),
]
