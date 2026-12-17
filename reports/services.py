"""Domain services for consolidated hours reports (JSON and CSV)."""

import csv
import io
import uuid
from datetime import date, timedelta
from decimal import Decimal

from punch_clock.models import PunchClock
from punch_clock.services import (
    ZERO_HOURS,
    build_work_sessions,
    filter_sessions_by_date,
    format_hours,
)


def generate_consolidated_report(*, start_date: date, end_date: date) -> dict:
    """Aggregate hours worked per employee and total hours over [start_date, end_date]."""
    punches = (
        PunchClock.objects.select_related("user")
        .filter(
            timestamp__date__gte=start_date,
            timestamp__date__lte=end_date + timedelta(days=1),
        )
        .order_by("user_id", "timestamp", "created_at")
    )

    sessions = build_work_sessions(punches)
    filtered = filter_sessions_by_date(sessions, start_date=start_date, end_date=end_date)

    employee_names: dict[uuid.UUID, str] = {}
    employee_totals: dict[uuid.UUID, Decimal] = {}

    for session in filtered:
        employee_names[session.user_id] = session.employee_name
        employee_totals[session.user_id] = (
            employee_totals.get(session.user_id, ZERO_HOURS) + session.hours_worked
        )

    total_hours = sum(employee_totals.values(), ZERO_HOURS)
    employees = [
        {
            "name": employee_names[user_id],
            "hours_worked": format_hours(hours),
        }
        for user_id, hours in employee_totals.items()
    ]
    employees.sort(key=lambda item: item["name"].lower())

    return {
        "total_hours": format_hours(total_hours),
        "employees": employees,
    }


def render_report_csv(report: dict) -> str:
    """Render consolidated report dictionary into CSV using Python's standard csv module."""
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(["name", "hours_worked"])
    for employee in report["employees"]:
        writer.writerow([employee["name"], employee["hours_worked"]])
    writer.writerow(["TOTAL", report["total_hours"]])
    return buffer.getvalue()
