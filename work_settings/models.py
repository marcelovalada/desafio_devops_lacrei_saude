"""Work settings model (global workday policy)."""

import uuid
from decimal import Decimal

from django.db import models


class Settings(models.Model):
    """Logical singleton storing global workday hours and overtime multiplier."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    workday_hours = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=Decimal("8.00"),
    )
    overtime_rate = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=Decimal("1.50"),
    )
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Work Settings"
        verbose_name_plural = "Work Settings"
        ordering = ["-updated_at"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(workday_hours__gt=Decimal("0.00"))
                & models.Q(workday_hours__lte=Decimal("24.00")),
                name="work_settings_workday_hours_valid",
            ),
            models.CheckConstraint(
                condition=models.Q(overtime_rate__gte=Decimal("1.00")),
                name="work_settings_overtime_rate_valid",
            ),
        ]

    def __str__(self) -> str:
        return f"Settings(workday_hours={self.workday_hours}, overtime_rate={self.overtime_rate})"
