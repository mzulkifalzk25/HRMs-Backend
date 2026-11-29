from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework.permissions import AllowAny
from rest_framework.views import APIView

from apps.core.api.responses import success_response


class HealthView(APIView):
    """GET health/ (C.4): liveness for monitoring and the frontend's system check."""

    authentication_classes: list = []
    permission_classes = [AllowAny]

    @extend_schema(responses=None)
    def get(self, request):
        return success_response(
            {"status": "ok", "checked_at": timezone.localtime().isoformat(timespec="milliseconds")},
            "Service is healthy.",
        )
