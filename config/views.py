"""Infrastructure views for sistema_ponto."""

from django.http import HttpRequest, JsonResponse
from django.views.decorators.http import require_GET


@require_GET
def health_check(request: HttpRequest) -> JsonResponse:
    """Public liveness probe returning 200 OK without touching the database."""
    return JsonResponse({"status": "ok"}, status=200)
