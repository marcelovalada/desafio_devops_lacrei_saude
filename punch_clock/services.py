"""Domain services for punch clock state machine, work session pairing and hours calculation."""

import calendar
import uuid
from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal

from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import NotFound, ValidationError

from punch_clock.models import PunchClock
from users.models import User
from work_settings.models import Settings
from work_settings.services import get_active_settings

ZERO_HOURS = Decimal("0.00")
SECONDS_PER_HOUR = Decimal("3600")
TWO_PLACES = Decimal("0.01")


@dataclass(frozen=True)
class WorkSession:
    """Represents a paired (or open) work shift attributed to the UTC date of check-in."""

    user_id: uuid.UUID
    employee_name: str
    date: date
    check_in: datetime
    check_out: datetime | None
    hours_worked: Decimal

    @property
    def check_in_str(self) -> str:
        return self.check_in.astimezone(UTC).strftime("%H:%M")

    @property
    def check_out_str(self) -> str | None:
        if self.check_out is None:
            return None
        return self.check_out.astimezone(UTC).strftime("%H:%M")


def format_hours(value: Decimal) -> int | float:
    """Format Decimal hours cleanly for JSON (9.00 -> 9, 8.50 -> 8.5, 8.25 -> 8.25)."""
    quantized = value.quantize(TWO_PLACES, rounding=ROUND_HALF_UP)
    if quantized == quantized.to_integral_value():
        return int(quantized)
    return float(quantized)


def register_punch(
    *,
    user: User,
    punch_type: str,
    timestamp: datetime | None = None,
) -> PunchClock:
    """Atomically register a check-in or check-out enforcing state machine transitions."""
    if punch_type not in PunchClock.PunchType.values:
        raise ValidationError({"type": ["Tipo de batida inválido."]})

    with transaction.atomic():
        last_punch = (
            PunchClock.objects.filter(user=user).order_by("-timestamp", "-created_at").first()
        )

        if punch_type == PunchClock.PunchType.CHECK_IN:
            if last_punch is not None and last_punch.type == PunchClock.PunchType.CHECK_IN:
                raise ValidationError(
                    {
                        "detail": (
                            "Já existe um check-in em aberto. "
                            "Registre o check-out antes de um novo check-in."
                        )
                    }
                )
        else:
            if last_punch is None or last_punch.type == PunchClock.PunchType.CHECK_OUT:
                raise ValidationError(
                    {"detail": "Não há check-in em aberto para realizar check-out."}
                )

        return PunchClock.objects.create(
            user=user,
            type=punch_type,
            timestamp=timestamp or timezone.now(),
        )


def build_work_sessions(punches: Iterable[PunchClock]) -> list[WorkSession]:
    """Deterministically pair check-in and check-out events per user into WorkSessions."""
    sorted_punches = sorted(
        punches,
        key=lambda p: (str(p.user_id), p.timestamp, p.created_at),
    )

    sessions: list[WorkSession] = []
    open_checkins: dict[uuid.UUID, PunchClock] = {}

    for punch in sorted_punches:
        if punch.type == PunchClock.PunchType.CHECK_IN:
            previous_open = open_checkins.get(punch.user_id)
            if previous_open is not None:
                sessions.append(_make_open_session(previous_open))
            open_checkins[punch.user_id] = punch
        elif punch.type == PunchClock.PunchType.CHECK_OUT:
            checkin = open_checkins.pop(punch.user_id, None)
            if checkin is not None:
                delta_seconds = max(0, int((punch.timestamp - checkin.timestamp).total_seconds()))
                hours = (Decimal(delta_seconds) / SECONDS_PER_HOUR).quantize(
                    TWO_PLACES, rounding=ROUND_HALF_UP
                )
                session_date = checkin.timestamp.astimezone(UTC).date()
                sessions.append(
                    WorkSession(
                        user_id=checkin.user_id,
                        employee_name=checkin.user.name,
                        date=session_date,
                        check_in=checkin.timestamp,
                        check_out=punch.timestamp,
                        hours_worked=hours,
                    )
                )

    for open_punch in open_checkins.values():
        sessions.append(_make_open_session(open_punch))

    sessions.sort(key=lambda s: (s.check_in, s.employee_name))
    return sessions


def _make_open_session(checkin: PunchClock) -> WorkSession:
    return WorkSession(
        user_id=checkin.user_id,
        employee_name=checkin.user.name,
        date=checkin.timestamp.astimezone(UTC).date(),
        check_in=checkin.timestamp,
        check_out=None,
        hours_worked=ZERO_HOURS,
    )


def resolve_date_range(
    *,
    period: str | None = None,
    reference_date: date | None = None,
    start_date: date | None = None,
    end_date: date | None = None,
) -> tuple[date | None, date | None]:
    """Resolve effective inclusive [start_date, end_date] from period or explicit bounds."""
    if start_date and end_date and start_date > end_date:
        raise ValidationError({"detail": "startDate não pode ser maior que endDate."})

    effective_start = start_date
    effective_end = end_date

    if period:
        ref = reference_date or timezone.now().astimezone(UTC).date()
        if period == "day":
            p_start, p_end = ref, ref
        elif period == "week":
            p_start = ref - timedelta(days=ref.weekday())
            p_end = p_start + timedelta(days=6)
        elif period == "month":
            p_start = ref.replace(day=1)
            last_day = calendar.monthrange(ref.year, ref.month)[1]
            p_end = ref.replace(day=last_day)
        else:
            raise ValidationError({"period": ["Período inválido. Use day, week ou month."]})

        effective_start = max(effective_start, p_start) if effective_start else p_start
        effective_end = min(effective_end, p_end) if effective_end else p_end

    return effective_start, effective_end


def filter_sessions_by_date(
    sessions: Iterable[WorkSession],
    start_date: date | None = None,
    end_date: date | None = None,
) -> list[WorkSession]:
    """Filter WorkSessions by their check-in UTC date within [start_date, end_date]."""
    result: list[WorkSession] = []
    for session in sessions:
        if start_date and session.date < start_date:
            continue
        if end_date and session.date > end_date:
            continue
        result.append(session)
    return result


def get_user_punch_history(
    *,
    user: User,
    period: str | None = None,
    reference_date: date | None = None,
    start_date: date | None = None,
    end_date: date | None = None,
) -> list[dict]:
    """Return chronological work sessions exclusively for the given user."""
    effective_start, effective_end = resolve_date_range(
        period=period,
        reference_date=reference_date,
        start_date=start_date,
        end_date=end_date,
    )

    queryset = PunchClock.objects.select_related("user").filter(user=user)
    if effective_start:
        queryset = queryset.filter(timestamp__date__gte=effective_start)
    if effective_end:
        queryset = queryset.filter(timestamp__date__lte=effective_end + timedelta(days=1))

    sessions = build_work_sessions(queryset.order_by("timestamp", "created_at"))
    filtered = filter_sessions_by_date(sessions, effective_start, effective_end)

    return [
        {
            "date": session.date.isoformat(),
            "check-in": session.check_in_str,
            "check-out": session.check_out_str,
            "hours_worked": format_hours(session.hours_worked),
        }
        for session in filtered
    ]


def get_admin_punch_records(
    *,
    employee_id: uuid.UUID | None = None,
    start_date: date | None = None,
    end_date: date | None = None,
) -> list[dict]:
    """Return work sessions across employees with select_related('user') and optional filters."""
    if start_date and end_date and start_date > end_date:
        raise ValidationError({"detail": "startDate não pode ser maior que endDate."})

    if employee_id is not None and not User.objects.filter(id=employee_id).exists():
        raise NotFound("Funcionário não encontrado.")

    queryset = PunchClock.objects.select_related("user")
    if employee_id is not None:
        queryset = queryset.filter(user_id=employee_id)
    if start_date:
        queryset = queryset.filter(timestamp__date__gte=start_date)
    if end_date:
        queryset = queryset.filter(timestamp__date__lte=end_date + timedelta(days=1))

    sessions = build_work_sessions(queryset.order_by("user_id", "timestamp", "created_at"))
    filtered = filter_sessions_by_date(sessions, start_date, end_date)

    return [
        {
            "employee": session.employee_name,
            "date": session.date.isoformat(),
            "check-in": session.check_in_str,
            "check-out": session.check_out_str,
            "hours_worked": format_hours(session.hours_worked),
        }
        for session in filtered
    ]


def calculate_overtime(
    sessions: Iterable[WorkSession],
    settings_obj: Settings | None = None,
) -> dict[str, Decimal]:
    """Calculate total, overtime and weighted overtime hours using global work_settings."""
    active_settings = settings_obj or get_active_settings()
    daily_totals: dict[tuple[uuid.UUID, date], Decimal] = defaultdict(lambda: ZERO_HOURS)

    for session in sessions:
        daily_totals[(session.user_id, session.date)] += session.hours_worked

    total_hours = ZERO_HOURS
    overtime_hours = ZERO_HOURS
    for daily_hours in daily_totals.values():
        total_hours += daily_hours
        if daily_hours > active_settings.workday_hours:
            overtime_hours += daily_hours - active_settings.workday_hours

    total_hours = total_hours.quantize(TWO_PLACES, rounding=ROUND_HALF_UP)
    overtime_hours = overtime_hours.quantize(TWO_PLACES, rounding=ROUND_HALF_UP)
    weighted_overtime_hours = (overtime_hours * active_settings.overtime_rate).quantize(
        TWO_PLACES, rounding=ROUND_HALF_UP
    )

    return {
        "total_hours": total_hours,
        "overtime_hours": overtime_hours,
        "weighted_overtime_hours": weighted_overtime_hours,
    }
