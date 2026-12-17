from datetime import UTC, date, datetime
from decimal import Decimal

from django.test import TestCase

from punch_clock.models import PunchClock
from punch_clock.services import (
    build_work_sessions,
    calculate_overtime,
    format_hours,
    get_user_punch_history,
    register_punch,
)
from users.models import User
from work_settings.services import update_active_settings


def utc_dt(year: int, month: int, day: int, hour: int, minute: int = 0) -> datetime:
    return datetime(year, month, day, hour, minute, tzinfo=UTC)


class PunchClockServicesTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            email="dev@example.com",
            name="Fulano da Silva",
            password="password123",
            role=User.Role.EMPLOYEE,
        )

    def test_simple_pairing_returns_exact_hours(self):
        register_punch(user=self.user, punch_type="check-in", timestamp=utc_dt(2024, 11, 21, 8, 0))
        register_punch(
            user=self.user, punch_type="check-out", timestamp=utc_dt(2024, 11, 21, 17, 0)
        )

        sessions = build_work_sessions(PunchClock.objects.select_related("user"))
        self.assertEqual(len(sessions), 1)
        self.assertEqual(sessions[0].date, date(2024, 11, 21))
        self.assertEqual(sessions[0].check_in_str, "08:00")
        self.assertEqual(sessions[0].check_out_str, "17:00")
        self.assertEqual(sessions[0].hours_worked, Decimal("9.00"))
        self.assertEqual(format_hours(sessions[0].hours_worked), 9)

    def test_multiple_pairs_same_day_and_decimal_precision(self):
        register_punch(user=self.user, punch_type="check-in", timestamp=utc_dt(2024, 11, 21, 8, 0))
        register_punch(
            user=self.user, punch_type="check-out", timestamp=utc_dt(2024, 11, 21, 12, 0)
        )
        register_punch(user=self.user, punch_type="check-in", timestamp=utc_dt(2024, 11, 21, 13, 0))
        register_punch(
            user=self.user, punch_type="check-out", timestamp=utc_dt(2024, 11, 21, 17, 20)
        )

        sessions = build_work_sessions(PunchClock.objects.select_related("user"))
        self.assertEqual(len(sessions), 2)
        self.assertEqual(sessions[0].hours_worked, Decimal("4.00"))
        self.assertEqual(sessions[1].hours_worked, Decimal("4.33"))
        self.assertEqual(format_hours(sessions[1].hours_worked), 4.33)

    def test_overnight_shift_attributed_to_checkin_date(self):
        register_punch(user=self.user, punch_type="check-in", timestamp=utc_dt(2024, 11, 21, 22, 0))
        register_punch(user=self.user, punch_type="check-out", timestamp=utc_dt(2024, 11, 22, 6, 0))

        sessions = build_work_sessions(PunchClock.objects.select_related("user"))
        self.assertEqual(len(sessions), 1)
        self.assertEqual(sessions[0].date, date(2024, 11, 21))
        self.assertEqual(sessions[0].check_in_str, "22:00")
        self.assertEqual(sessions[0].check_out_str, "06:00")
        self.assertEqual(sessions[0].hours_worked, Decimal("8.00"))

        day_history = get_user_punch_history(
            user=self.user,
            period="day",
            reference_date=date(2024, 11, 21),
        )
        self.assertEqual(len(day_history), 1)
        self.assertEqual(day_history[0]["hours_worked"], 8)

    def test_open_punch_is_deterministic_with_zero_hours(self):
        register_punch(user=self.user, punch_type="check-in", timestamp=utc_dt(2024, 11, 21, 9, 15))

        sessions = build_work_sessions(PunchClock.objects.select_related("user"))
        self.assertEqual(len(sessions), 1)
        self.assertIsNone(sessions[0].check_out)
        self.assertIsNone(sessions[0].check_out_str)
        self.assertEqual(sessions[0].hours_worked, Decimal("0.00"))
        self.assertEqual(format_hours(sessions[0].hours_worked), 0)

    def test_period_filters_day_week_and_month(self):
        # Monday 2024-11-18
        register_punch(user=self.user, punch_type="check-in", timestamp=utc_dt(2024, 11, 18, 8, 0))
        register_punch(
            user=self.user, punch_type="check-out", timestamp=utc_dt(2024, 11, 18, 16, 0)
        )
        # Thursday 2024-11-21 (same week)
        register_punch(user=self.user, punch_type="check-in", timestamp=utc_dt(2024, 11, 21, 8, 0))
        register_punch(
            user=self.user, punch_type="check-out", timestamp=utc_dt(2024, 11, 21, 17, 0)
        )
        # Next week, same month: 2024-11-28
        register_punch(user=self.user, punch_type="check-in", timestamp=utc_dt(2024, 11, 28, 9, 0))
        register_punch(
            user=self.user, punch_type="check-out", timestamp=utc_dt(2024, 11, 28, 15, 0)
        )
        # Next month: 2024-12-02
        register_punch(user=self.user, punch_type="check-in", timestamp=utc_dt(2024, 12, 2, 8, 0))
        register_punch(user=self.user, punch_type="check-out", timestamp=utc_dt(2024, 12, 2, 16, 0))

        day_res = get_user_punch_history(
            user=self.user, period="day", reference_date=date(2024, 11, 21)
        )
        self.assertEqual([item["date"] for item in day_res], ["2024-11-21"])

        week_res = get_user_punch_history(
            user=self.user, period="week", reference_date=date(2024, 11, 21)
        )
        self.assertEqual([item["date"] for item in week_res], ["2024-11-18", "2024-11-21"])

        month_res = get_user_punch_history(
            user=self.user, period="month", reference_date=date(2024, 11, 21)
        )
        self.assertEqual(
            [item["date"] for item in month_res],
            ["2024-11-18", "2024-11-21", "2024-11-28"],
        )

    def test_overtime_calculation_uses_active_work_settings(self):
        update_active_settings(workday_hours=Decimal("8.00"), overtime_rate=Decimal("1.50"))

        # Day 1: 4h + 6h = 10h -> 2h overtime -> 3h weighted overtime
        register_punch(user=self.user, punch_type="check-in", timestamp=utc_dt(2024, 11, 21, 8, 0))
        register_punch(
            user=self.user, punch_type="check-out", timestamp=utc_dt(2024, 11, 21, 12, 0)
        )
        register_punch(user=self.user, punch_type="check-in", timestamp=utc_dt(2024, 11, 21, 13, 0))
        register_punch(
            user=self.user, punch_type="check-out", timestamp=utc_dt(2024, 11, 21, 19, 0)
        )
        # Day 2: 7h -> 0h overtime
        register_punch(user=self.user, punch_type="check-in", timestamp=utc_dt(2024, 11, 22, 9, 0))
        register_punch(
            user=self.user, punch_type="check-out", timestamp=utc_dt(2024, 11, 22, 16, 0)
        )

        sessions = build_work_sessions(PunchClock.objects.select_related("user"))
        overtime = calculate_overtime(sessions)

        self.assertEqual(overtime["total_hours"], Decimal("17.00"))
        self.assertEqual(overtime["overtime_hours"], Decimal("2.00"))
        self.assertEqual(overtime["weighted_overtime_hours"], Decimal("3.00"))
