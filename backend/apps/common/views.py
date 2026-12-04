"""Common utility views (e.g. backend health check)."""
from django.core.cache import cache
from django.db import connection
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.ai_integration.client import ai_client


class HealthCheckView(APIView):
    """Check database, cache/Redis, and AI service health without exposing secrets."""

    permission_classes = [permissions.AllowAny]
    authentication_classes = []

    @extend_schema(tags=["System"], responses={200: OpenApiTypes.OBJECT}, summary="Backend & AI service health check")
    def get(self, request):
        db_ok = True
        try:
            with connection.cursor() as cursor:
                cursor.execute("SELECT 1")
                cursor.fetchone()
        except Exception:
            db_ok = False

        cache_ok = True
        try:
            cache.set("sanaii:healthcheck", "ok", timeout=5)
            cache_ok = cache.get("sanaii:healthcheck") == "ok"
        except Exception:
            cache_ok = False

        ai_status = ai_client.health()
        overall_ok = db_ok and cache_ok
        http_status = status.HTTP_200_OK if overall_ok else status.HTTP_503_SERVICE_UNAVAILABLE
        return Response(
            {
                "status": "ok" if overall_ok else "degraded",
                "database": "ok" if db_ok else "error",
                "cache": "ok" if cache_ok else "error",
                "ai_service": ai_status,
            },
            status=http_status,
        )
