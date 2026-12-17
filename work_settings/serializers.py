"""Input and output serializers for global workday settings."""

from decimal import Decimal

from rest_framework import serializers


class WorkSettingsInputSerializer(serializers.Serializer):
    workday_hours = serializers.DecimalField(
        max_digits=5,
        decimal_places=2,
        min_value=Decimal("0.50"),
        max_value=Decimal("24.00"),
    )
    overtime_rate = serializers.DecimalField(
        max_digits=5,
        decimal_places=2,
        min_value=Decimal("1.00"),
        max_value=Decimal("10.00"),
    )


class WorkSettingsOutputSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    workday_hours = serializers.DecimalField(max_digits=5, decimal_places=2)
    overtime_rate = serializers.DecimalField(max_digits=5, decimal_places=2)
    updated_at = serializers.DateTimeField()
