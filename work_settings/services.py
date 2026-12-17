"""Domain services for global workday settings."""

from decimal import Decimal

from django.db import transaction

from work_settings.models import Settings

DEFAULT_WORKDAY_HOURS = Decimal("8.00")
DEFAULT_OVERTIME_RATE = Decimal("1.50")


def get_active_settings() -> Settings:
    """Return the active Settings singleton, creating defaults atomically if missing."""
    with transaction.atomic():
        settings_obj = Settings.objects.order_by("updated_at").first()
        if settings_obj is None:
            settings_obj = Settings.objects.create(
                workday_hours=DEFAULT_WORKDAY_HOURS,
                overtime_rate=DEFAULT_OVERTIME_RATE,
            )
        return settings_obj


def update_active_settings(
    *,
    workday_hours: Decimal | None = None,
    overtime_rate: Decimal | None = None,
) -> Settings:
    """Update the active Settings singleton atomically and return it."""
    with transaction.atomic():
        settings_obj = get_active_settings()
        updated_fields: list[str] = []

        if workday_hours is not None:
            settings_obj.workday_hours = workday_hours
            updated_fields.append("workday_hours")

        if overtime_rate is not None:
            settings_obj.overtime_rate = overtime_rate
            updated_fields.append("overtime_rate")

        if updated_fields:
            updated_fields.append("updated_at")
            settings_obj.save(update_fields=updated_fields)

        return settings_obj
