"""Reports (J.1-J.4): scoped, read-only; CSV is built in the browser (D-097)."""

from drf_spectacular.utils import extend_schema
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.api.permissions import IsAppUser
from reports.api.serializers.query import ReportQuerySerializer
from reports.use_cases.reports import ReportUseCase
from shared.responses import USE_CASE_ERRORS, success_response, use_case_error_response


class _ReportView(APIView):
    permission_classes = [IsAppUser]
    report = ""
    message = ""

    @extend_schema(parameters=[ReportQuerySerializer], responses=None)
    def get(self, request: Request) -> Response:
        query = ReportQuerySerializer(data=request.query_params)
        query.is_valid(raise_exception=True)
        try:
            data = ReportUseCase().execute(request.user, self.report, query.validated_data)
        except USE_CASE_ERRORS as exc:
            return use_case_error_response(exc)
        return success_response(data, self.message)


class AttendanceReportView(_ReportView):
    report, message = "attendance", "Attendance report."


class LeaveReportView(_ReportView):
    report, message = "leave", "Leave report."


class EmployeesReportView(_ReportView):
    report, message = "employees", "Employees report."


class DepartmentsReportView(_ReportView):
    report, message = "departments", "Departments report."
