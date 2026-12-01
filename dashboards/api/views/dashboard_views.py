"""Role dashboards (J.5): `GET dashboard/<role>/`, each only for that role."""

from drf_spectacular.utils import extend_schema
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.api.permissions import IsAppUser
from dashboards.use_cases.dashboards import DashboardUseCase
from shared.responses import USE_CASE_ERRORS, success_response, use_case_error_response

SLUGS = {
    "hr": "hr_admin",
    "manager": "manager",
    "senior-pm": "senior_pm",
    "associate-pm": "associate_pm",
    "team-lead": "team_lead",
    "employee": "employee",
}


class DashboardView(APIView):
    permission_classes = [IsAppUser]

    @extend_schema(responses=None)
    def get(self, request: Request, slug: str) -> Response:
        role = SLUGS.get(slug)
        if role is None:
            return use_case_error_response(PermissionError())
        try:
            data = DashboardUseCase().execute(request.user, role)
        except USE_CASE_ERRORS as exc:
            return use_case_error_response(exc)
        return success_response(data, "Dashboard.")
