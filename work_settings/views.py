"""Thin DRF view for global workday settings (admin only)."""

from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from users.permissions import IsAdminRole
from work_settings.serializers import WorkSettingsInputSerializer, WorkSettingsOutputSerializer
from work_settings.services import get_active_settings, update_active_settings


class WorkSettingsView(APIView):
    permission_classes = [IsAuthenticated, IsAdminRole]

    def get(self, request: Request) -> Response:
        settings_obj = get_active_settings()
        output_serializer = WorkSettingsOutputSerializer(settings_obj)
        return Response(output_serializer.data, status=status.HTTP_200_OK)

    def put(self, request: Request) -> Response:
        input_serializer = WorkSettingsInputSerializer(data=request.data)
        input_serializer.is_valid(raise_exception=True)
        settings_obj = update_active_settings(**input_serializer.validated_data)
        output_serializer = WorkSettingsOutputSerializer(settings_obj)
        return Response(output_serializer.data, status=status.HTTP_200_OK)

    def patch(self, request: Request) -> Response:
        input_serializer = WorkSettingsInputSerializer(data=request.data, partial=True)
        input_serializer.is_valid(raise_exception=True)
        settings_obj = update_active_settings(**input_serializer.validated_data)
        output_serializer = WorkSettingsOutputSerializer(settings_obj)
        return Response(output_serializer.data, status=status.HTTP_200_OK)
