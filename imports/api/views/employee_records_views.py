"""`POST employees/import/`: HR uploads their employee record sheet; one call creates the records
(no login accounts; see `POST employees/accounts/`). `dry_run=true` previews only."""

from drf_spectacular.utils import extend_schema
from rest_framework import serializers, status
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.api.permissions import IsHRAdmin
from imports.use_cases.employee_records import ImportEmployeeRecordsUseCase
from shared.responses import USE_CASE_ERRORS, success_response, use_case_error_response


class EmployeeRecordsWriteSerializer(serializers.Serializer):
    file = serializers.FileField(allow_empty_file=True)
    dry_run = serializers.BooleanField(default=False)
    department_id = serializers.UUIDField(required=False, allow_null=True)


class EmployeeRecordsImportView(APIView):
    permission_classes = [IsHRAdmin]
    parser_classes = [MultiPartParser, FormParser]

    @extend_schema(request=EmployeeRecordsWriteSerializer, responses=None)
    def post(self, request: Request) -> Response:
        serializer = EmployeeRecordsWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        try:
            result = ImportEmployeeRecordsUseCase().execute(
                request.user,
                file=data["file"],
                dry_run=data["dry_run"],
                department_id=data.get("department_id"),
            )
        except USE_CASE_ERRORS as exc:
            return use_case_error_response(exc)
        created = result["summary"]["create"]
        if result["dry_run"]:
            return success_response(result, f"Preview: {created} employee(s) would be created.")
        return success_response(
            result, f"{created} employee record(s) created.", status.HTTP_201_CREATED
        )
