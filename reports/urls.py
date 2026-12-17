"""URL routes for the reports app."""

from django.urls import path

from reports.views import AdminReportView

urlpatterns = [
    path("admin/reports", AdminReportView.as_view(), name="admin-reports"),
]
