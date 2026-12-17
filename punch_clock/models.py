"""PunchClock model for electronic time tracking."""

import uuid

from django.conf import settings
from django.db import models
from django.utils import timezone


class PunchClock(models.Model):
    """Stores individual check-in and check-out events in UTC."""

    class PunchType(models.TextChoices):
        CHECK_IN = "check-in", "Check-in"
        CHECK_OUT = "check-out", "Check-out"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="punch_clocks",
        db_column="user_id",
    )
    type = models.CharField(max_length=16, choices=PunchType.choices)
    timestamp = models.DateTimeField(default=timezone.now, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["timestamp", "created_at"]
        indexes = [
            models.Index(fields=["user", "timestamp"], name="idx_punch_user_ts"),
            models.Index(fields=["timestamp"], name="idx_punch_ts"),
        ]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(type__in=["check-in", "check-out"]),
                name="punch_clock_type_valid",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.user_id} - {self.type} @ {self.timestamp.isoformat()}"
