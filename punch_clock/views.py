"""Thin DRF views for punch clock registration, employee history and admin listing."""

from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from punch_clock.serializers import (
    AdminPunchClockItemSerializer,
    AdminPunchClockQuerySerializer,
    PunchClockInputSerializer,
    PunchClockOutputSerializer,
    PunchHistoryItemSerializer,
    PunchHistoryQuerySerializer,
)
from punch_clock.services import (
    get_admin_punch_records,
    get_user_punch_history,
    register_punch,
)
from users.permissions import IsAdminRole


class PunchClockView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request: Request) -> Response:
        input_serializer = PunchClockInputSerializer(data=request.data)
        input_serializer.is_valid(raise_exception=True)

        punch = register_punch(
            user=request.user,
            punch_type=input_serializer.validated_data["type"],
        )
        output_serializer = PunchClockOutputSerializer(
            {
                "message": "Ponto registrado com sucesso",
                "timestamp": punch.timestamp,
            }
        )
        return Response(output_serializer.data, status=status.HTTP_201_CREATED)


class PunchHistoryView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request: Request) -> Response:
        query_serializer = PunchHistoryQuerySerializer(data=request.query_params)
        query_serializer.is_valid(raise_exception=True)
        params = query_serializer.validated_data

        records = get_user_punch_history(
            user=request.user,
            period=params.get("period"),
            reference_date=params.get("date"),
            start_date=params.get("startDate"),
            end_date=params.get("endDate"),
        )
        output_serializer = PunchHistoryItemSerializer(records, many=True)
        return Response(output_serializer.data, status=status.HTTP_200_OK)


class AdminPunchClockListView(APIView):
    permission_classes = [IsAuthenticated, IsAdminRole]

    def get(self, request: Request) -> Response:
        query_serializer = AdminPunchClockQuerySerializer(data=request.query_params)
        query_serializer.is_valid(raise_exception=True)
        params = query_serializer.validated_data

        records = get_admin_punch_records(
            employee_id=params.get("employeeId"),
            start_date=params.get("startDate"),
            end_date=params.get("endDate"),
        )
        output_serializer = AdminPunchClockItemSerializer(records, many=True)
        return Response(output_serializer.data, status=status.HTTP_200_OK)
