"""Input and output serializers for punch clock endpoints."""

from rest_framework import serializers

from punch_clock.models import PunchClock


class HoursNumberField(serializers.Field):
    """Serializes clean int/float hours without forcing trailing .0 on whole integers."""

    def to_representation(self, value):
        return value

    def to_internal_value(self, data):
        return data


class PunchClockInputSerializer(serializers.Serializer):
    type = serializers.ChoiceField(choices=PunchClock.PunchType.choices, required=True)


class PunchClockOutputSerializer(serializers.Serializer):
    message = serializers.CharField()
    timestamp = serializers.DateTimeField()


class PunchHistoryQuerySerializer(serializers.Serializer):
    period = serializers.ChoiceField(choices=["day", "week", "month"], required=False)
    date = serializers.DateField(required=False, input_formats=["%Y-%m-%d"])
    startDate = serializers.DateField(required=False, input_formats=["%Y-%m-%d"])
    endDate = serializers.DateField(required=False, input_formats=["%Y-%m-%d"])

    def validate(self, attrs):
        start_date = attrs.get("startDate")
        end_date = attrs.get("endDate")
        if start_date and end_date and start_date > end_date:
            raise serializers.ValidationError("startDate não pode ser maior que endDate.")
        return attrs


class PunchHistoryItemSerializer(serializers.Serializer):
    def get_fields(self):
        return {
            "date": serializers.CharField(),
            "check-in": serializers.CharField(),
            "check-out": serializers.CharField(allow_null=True),
            "hours_worked": HoursNumberField(),
        }


class AdminPunchClockQuerySerializer(serializers.Serializer):
    employeeId = serializers.UUIDField(required=False)
    startDate = serializers.DateField(required=False, input_formats=["%Y-%m-%d"])
    endDate = serializers.DateField(required=False, input_formats=["%Y-%m-%d"])

    def validate(self, attrs):
        start_date = attrs.get("startDate")
        end_date = attrs.get("endDate")
        if start_date and end_date and start_date > end_date:
            raise serializers.ValidationError("startDate não pode ser maior que endDate.")
        return attrs


class AdminPunchClockItemSerializer(serializers.Serializer):
    def get_fields(self):
        return {
            "employee": serializers.CharField(),
            "date": serializers.CharField(),
            "check-in": serializers.CharField(),
            "check-out": serializers.CharField(allow_null=True),
            "hours_worked": HoursNumberField(),
        }
