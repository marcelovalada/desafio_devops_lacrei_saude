"""Thin DRF view for consolidated administrative reports in JSON or CSV."""

from django.http import HttpResponse
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.renderers import BaseRenderer, JSONRenderer
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from reports.serializers import ConsolidatedReportSerializer, ReportQuerySerializer
from reports.services import generate_consolidated_report, render_report_csv
from users.permissions import IsAdminRole


class CSVPassthroughRenderer(BaseRenderer):
    media_type = "text/csv"
    format = "csv"
    charset = "utf-8"

    def render(self, data, accepted_media_type=None, renderer_context=None):
        if isinstance(data, bytes):
            return data
        return str(data).encode(self.charset)


class AdminReportView(APIView):
    permission_classes = [IsAuthenticated, IsAdminRole]
    renderer_classes = [JSONRenderer, CSVPassthroughRenderer]

    def get(self, request: Request) -> Response | HttpResponse:
        query_serializer = ReportQuerySerializer(data=request.query_params)
        query_serializer.is_valid(raise_exception=True)
        params = query_serializer.validated_data

        start_date = params["startDate"]
        end_date = params["endDate"]
        output_format = self._resolve_output_format(request, params)

        report = generate_consolidated_report(start_date=start_date, end_date=end_date)

        if output_format == "csv":
            csv_body = render_report_csv(report)
            response = HttpResponse(
                csv_body,
                content_type="text/csv; charset=utf-8",
                status=status.HTTP_200_OK,
            )
            filename = f"report_{start_date.isoformat()}_{end_date.isoformat()}.csv"
            response["Content-Disposition"] = f'attachment; filename="{filename}"'
            return response

        output_serializer = ConsolidatedReportSerializer(report)
        return Response(output_serializer.data, status=status.HTTP_200_OK)

    @staticmethod
    def _resolve_output_format(request: Request, params: dict) -> str:
        explicit = params.get("export") or params.get("format")
        if explicit:
            return explicit
        accept_header = request.META.get("HTTP_ACCEPT", "")
        if "text/csv" in accept_header:
            return "csv"
        return "json"
