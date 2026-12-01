"""Attendance correction requests (F10-F14, provisional D-099)."""

from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.api.permissions import IsAppUser
from attendance.api.serializers.record_read import CorrectionRequestReadSerializer
from attendance.api.serializers.record_write import (
    CorrectionRequestWriteSerializer,
    DecisionWriteSerializer,
    RequestListQuerySerializer,
)
from attendance.use_cases.requests import (
    CancelRequestUseCase,
    DecideRequestUseCase,
    ListRequestsUseCase,
    SubmitRequestUseCase,
)
from shared.pagination import StandardPagination
from shared.responses import USE_CASE_ERRORS, success_response, use_case_error_response


def _out(request: Request, item, message: str, code=status.HTTP_200_OK) -> Response:
    data = CorrectionRequestReadSerializer(item, context={"viewer": request.user}).data
    return success_response(data, message, code)


class CorrectionRequestListView(APIView):
    permission_classes = [IsAppUser]

    @extend_schema(responses=CorrectionRequestReadSerializer(many=True))
    def get(self, request: Request) -> Response:
        query = RequestListQuerySerializer(data=request.query_params)
        query.is_valid(raise_exception=True)
        try:
            items = ListRequestsUseCase().execute(
                request.user,
                scope=query.validated_data["scope"],
                status=query.validated_data.get("status"),
            )
        except USE_CASE_ERRORS as exc:
            return use_case_error_response(exc)
        paginator = StandardPagination()
        page = paginator.paginate_queryset(items, request, view=self)
        data = CorrectionRequestReadSerializer(
            page, many=True, context={"viewer": request.user}
        ).data
        return paginator.get_paginated_response(data, message="Correction requests.")

    @extend_schema(
        request=CorrectionRequestWriteSerializer, responses=CorrectionRequestReadSerializer
    )
    def post(self, request: Request) -> Response:
        serializer = CorrectionRequestWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            item = SubmitRequestUseCase().execute(request.user, dict(serializer.validated_data))
        except USE_CASE_ERRORS as exc:
            return use_case_error_response(exc)
        return _out(request, item, "Correction requested.", status.HTTP_201_CREATED)


class _DecisionView(APIView):
    permission_classes = [IsAppUser]
    approve = True
    message = ""

    @extend_schema(request=DecisionWriteSerializer, responses=CorrectionRequestReadSerializer)
    def post(self, request: Request, request_id) -> Response:
        serializer = DecisionWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            item = DecideRequestUseCase().execute(
                request.user,
                request_id,
                approve=self.approve,
                note=serializer.validated_data["note"],
            )
        except USE_CASE_ERRORS as exc:
            return use_case_error_response(exc)
        return _out(request, item, self.message)


class ApproveRequestView(_DecisionView):
    approve = True
    message = "Correction approved."


class DeclineRequestView(_DecisionView):
    approve = False
    message = "Correction declined."


class CancelRequestView(APIView):
    permission_classes = [IsAppUser]

    @extend_schema(request=None, responses=CorrectionRequestReadSerializer)
    def post(self, request: Request, request_id) -> Response:
        try:
            item = CancelRequestUseCase().execute(request.user, request_id)
        except USE_CASE_ERRORS as exc:
            return use_case_error_response(exc)
        return _out(request, item, "Request cancelled.")
