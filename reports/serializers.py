"""Input and output serializers for consolidated administrative reports."""

from rest_framework import serializers

from punch_clock.serializers import HoursNumberField


class ReportQuerySerializer(serializers.Serializer):
    startDate = serializers.DateField(required=True, input_formats=["%Y-%m-%d"])
    endDate = serializers.DateField(required=True, input_formats=["%Y-%m-%d"])
    export = serializers.ChoiceField(choices=["json", "csv"], required=False)
    format = serializers.ChoiceField(choices=["json", "csv"], required=False)

    def validate(self, attrs):
        if attrs["startDate"] > attrs["endDate"]:
            raise serializers.ValidationError("startDate não pode ser maior que endDate.")
        return attrs


class ReportEmployeeItemSerializer(serializers.Serializer):
    name = serializers.CharField()
    hours_worked = HoursNumberField()


class ConsolidatedReportSerializer(serializers.Serializer):
    total_hours = HoursNumberField()
    employees = ReportEmployeeItemSerializer(many=True)
