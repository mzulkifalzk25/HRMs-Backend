"""Excel imports (I1-I6): HR only; synchronous for up to 5,000 rows."""

from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.api.permissions import IsHRAdmin
from imports.api.serializers.job_read import ImportJobReadSerializer, ImportRowReadSerializer
from imports.api.serializers.job_write import DryRunWriteSerializer, UploadWriteSerializer
from imports.use_cases.jobs import (
    DryRunUseCase,
    ExecuteUseCase,
    GetJobUseCase,
    ListJobsUseCase,
    UploadUseCase,
)
from shared.responses import USE_CASE_ERRORS, success_response, use_case_error_response


def _run(job, rows) -> dict:
    return {"job": ImportJobReadSerializer(job).data, "rows": rows}


class ImportListCreateView(APIView):
    permission_classes = [IsHRAdmin]
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    @extend_schema(responses=ImportJobReadSerializer(many=True))
    def get(self, request: Request) -> Response:
        try:
            jobs = ListJobsUseCase().execute(request.user)
        except USE_CASE_ERRORS as exc:
            return use_case_error_response(exc)
        return success_response(ImportJobReadSerializer(jobs, many=True).data, "Imports.")

    @extend_schema(request=UploadWriteSerializer, responses=ImportJobReadSerializer)
    def post(self, request: Request) -> Response:
        serializer = UploadWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            job = UploadUseCase().execute(
                request.user,
                import_type=serializer.validated_data["type"],
                file=serializer.validated_data["file"],
            )
        except USE_CASE_ERRORS as exc:
            return use_case_error_response(exc)
        return success_response(
            ImportJobReadSerializer(job).data, "File uploaded.", status.HTTP_201_CREATED
        )


class ImportDetailView(APIView):
    permission_classes = [IsHRAdmin]

    @extend_schema(responses=ImportJobReadSerializer)
    def get(self, request: Request, job_id) -> Response:
        try:
            job = GetJobUseCase().execute(request.user, job_id)
        except USE_CASE_ERRORS as exc:
            return use_case_error_response(exc)
        return success_response(ImportJobReadSerializer(job).data, "Import.")


class ImportRowsView(APIView):
    permission_classes = [IsHRAdmin]

    @extend_schema(responses=ImportRowReadSerializer(many=True))
    def get(self, request: Request, job_id) -> Response:
        try:
            job = GetJobUseCase().execute(request.user, job_id)
        except USE_CASE_ERRORS as exc:
            return use_case_error_response(exc)
        return success_response(ImportRowReadSerializer(job.rows.all(), many=True).data, "Rows.")


class ImportDryRunView(APIView):
    permission_classes = [IsHRAdmin]

    @extend_schema(request=DryRunWriteSerializer, responses=None)
    def post(self, request: Request, job_id) -> Response:
        serializer = DryRunWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            job, rows = DryRunUseCase().execute(request.user, job_id, **serializer.validated_data)
        except USE_CASE_ERRORS as exc:
            return use_case_error_response(exc)
        return success_response(_run(job, rows), "Dry run finished. Nothing was changed.")


class ImportExecuteView(APIView):
    permission_classes = [IsHRAdmin]

    @extend_schema(request=None, responses=None)
    def post(self, request: Request, job_id) -> Response:
        try:
            job, rows = ExecuteUseCase().execute(request.user, job_id)
        except USE_CASE_ERRORS as exc:
            return use_case_error_response(exc)
        return success_response(_run(job, rows), "Import finished.")
