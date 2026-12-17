"""URL routes for the punch_clock app."""

from django.urls import path

from punch_clock.views import AdminPunchClockListView, PunchClockView, PunchHistoryView

urlpatterns = [
    path("punch-clock", PunchClockView.as_view(), name="punch-clock"),
    path("punch-clock/history", PunchHistoryView.as_view(), name="punch-clock-history"),
    path("admin/punch-clock", AdminPunchClockListView.as_view(), name="admin-punch-clock"),
]
