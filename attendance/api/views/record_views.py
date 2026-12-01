"""Attendance records (F1-F9). The server takes the time; the backend is authoritative (D-028)."""

from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.api.permissions import IsAppUser, IsHRAdmin
from attendance.api.filters.records import AttendanceRecordFilter
from attendance.api.serializers.record_read import (
    AttendanceRecordReadSerializer,
    CorrectionReadSerializer,
    SummaryReadSerializer,
    TodayReadSerializer,
)
from attendance.api.serializers.record_write import CorrectionWriteSerializer, RangeQuerySerializer
from attendance.use_cases.records import (
    CheckInUseCase,
    CheckOutUseCase,
    CorrectRecordUseCase,
    GetRecordUseCase,
    ListCorrectionsUseCase,
    ListMineUseCase,
    ListRecordsUseCase,
    SummaryUseCase,
    TodayUseCase,
)
from shared.pagination import ExportPagination
from shared.responses import USE_CASE_ERRORS, success_response, use_case_error_response


class TodayView(APIView):
    permission_classes = [IsAppUser]

    @extend_schema(responses=TodayReadSerializer)
    def get(self, request: Request) -> Response:
        try:
            day, record = TodayUseCase().execute(request.user)
        except USE_CASE_ERRORS as exc:
            return use_case_error_response(exc)
        data = TodayReadSerializer({"date": day, "record": record}).data
        return success_response(data, "Today.")


class CheckInView(APIView):
    permission_classes = [IsAppUser]

    @extend_schema(request=None, responses=AttendanceRecordReadSerializer)
    def post(self, request: Request) -> Response:
        try:
            record = CheckInUseCase().execute(request.user)
        except USE_CASE_ERRORS as exc:
            return use_case_error_response(exc)
        return success_response(
            AttendanceRecordReadSerializer(record).data, "Checked in.", status.HTTP_201_CREATED
        )


class CheckOutView(APIView):
    permission_classes = [IsAppUser]

    @extend_schema(request=None, responses=AttendanceRecordReadSerializer)
    def post(self, request: Request) -> Response:
        try:
            record = CheckOutUseCase().execute(request.user)
        except USE_CASE_ERRORS as exc:
            return use_case_error_response(exc)
        return success_response(AttendanceRecordReadSerializer(record).data, "Checked out.")


class MyAttendanceView(APIView):
    permission_classes = [IsAppUser]

    @extend_schema(responses=AttendanceRecordReadSerializer(many=True))
    def get(self, request: Request) -> Response:
        query = RangeQuerySerializer(data=request.query_params)
        query.is_valid(raise_exception=True)
        try:
            records = ListMineUseCase().execute(
                request.user,
                start=query.validated_data.get("from_"),
                end=query.validated_data.get("to"),
            )
        except USE_CASE_ERRORS as exc:
            return use_case_error_response(exc)
        return success_response(
            AttendanceRecordReadSerializer(records, many=True).data, "My attendance."
        )


class AttendanceListView(APIView):
    permission_classes = [IsAppUser]

    @extend_schema(responses=AttendanceRecordReadSerializer(many=True))
    def get(self, request: Request) -> Response:
        try:
            records = ListRecordsUseCase().execute(request.user)
        except USE_CASE_ERRORS as exc:
            return use_case_error_response(exc)
        filtered = AttendanceRecordFilter(request.query_params, queryset=records, request=request)
        if not filtered.is_valid():
            return use_case_error_response(ValueError("The filters are not valid."))
        paginator = ExportPagination()
        page = paginator.paginate_queryset(filtered.qs, request, view=self)
        data = AttendanceRecordReadSerializer(page, many=True).data
        return paginator.get_paginated_response(data, message="Attendance records.")


class AttendanceDetailView(APIView):
    permission_classes = [IsAppUser]

    @extend_schema(responses=AttendanceRecordReadSerializer)
    def get(self, request: Request, record_id) -> Response:
        try:
            record = GetRecordUseCase().execute(request.user, record_id)
        except USE_CASE_ERRORS as exc:
            return use_case_error_response(exc)
        return success_response(AttendanceRecordReadSerializer(record).data, "Attendance record.")


class CorrectionsView(APIView):
    def get_permissions(self):
        return [IsAppUser()] if self.request.method == "GET" else [IsHRAdmin()]

    @extend_schema(responses=CorrectionReadSerializer(many=True))
    def get(self, request: Request, record_id) -> Response:
        try:
            corrections = ListCorrectionsUseCase().execute(request.user, record_id)
        except USE_CASE_ERRORS as exc:
            return use_case_error_response(exc)
        return success_response(
            CorrectionReadSerializer(corrections, many=True).data, "Corrections."
        )

    @extend_schema(request=CorrectionWriteSerializer, responses=AttendanceRecordReadSerializer)
    def post(self, request: Request, record_id) -> Response:
        serializer = CorrectionWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            record = CorrectRecordUseCase().execute(
                request.user, record_id, dict(serializer.validated_data)
            )
        except USE_CASE_ERRORS as exc:
            return use_case_error_response(exc)
        return success_response(AttendanceRecordReadSerializer(record).data, "Record corrected.")


class SummaryView(APIView):
    permission_classes = [IsAppUser]

    @extend_schema(responses=SummaryReadSerializer)
    def get(self, request: Request) -> Response:
        try:
            summary = SummaryUseCase().execute(request.user)
        except USE_CASE_ERRORS as exc:
            return use_case_error_response(exc)
        return success_response(SummaryReadSerializer(summary).data, "Attendance summary.")
