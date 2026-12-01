"""Settings (contract K): everyone reads (holidays page, leave form), HR writes; audited."""

from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.api.permissions import IsAppUser, IsHRAdmin
from company_settings.api.serializers.settings_read import SettingsReadSerializer
from company_settings.api.serializers.settings_write import (
    ApprovalsWriteSerializer,
    CompanyWriteSerializer,
    DefaultAllocationWriteSerializer,
    HolidayWriteSerializer,
)
from company_settings.use_cases.settings import (
    AddHolidayUseCase,
    GetSettingsUseCase,
    RemoveHolidayUseCase,
    UpdateAllocationUseCase,
    UpdateApprovalsUseCase,
    UpdateCompanyUseCase,
)
from shared.responses import USE_CASE_ERRORS, success_response, use_case_error_response


def _write(request: Request, serializer_class, use_case, message: str, code=status.HTTP_200_OK):
    serializer = serializer_class(data=request.data)
    serializer.is_valid(raise_exception=True)
    try:
        settings = use_case().execute(request.user, dict(serializer.validated_data))
    except USE_CASE_ERRORS as exc:
        return use_case_error_response(exc)
    return success_response(SettingsReadSerializer(settings).data, message, code)


class SettingsView(APIView):
    permission_classes = [IsAppUser]

    @extend_schema(responses=SettingsReadSerializer)
    def get(self, request: Request) -> Response:
        try:
            settings = GetSettingsUseCase().execute(request.user)
        except USE_CASE_ERRORS as exc:
            return use_case_error_response(exc)
        return success_response(SettingsReadSerializer(settings).data, "Settings.")


class CompanySettingsView(APIView):
    permission_classes = [IsHRAdmin]

    @extend_schema(request=CompanyWriteSerializer, responses=SettingsReadSerializer)
    def put(self, request: Request) -> Response:
        return _write(request, CompanyWriteSerializer, UpdateCompanyUseCase, "Company updated.")


class AllocationSettingsView(APIView):
    permission_classes = [IsHRAdmin]

    @extend_schema(request=DefaultAllocationWriteSerializer, responses=SettingsReadSerializer)
    def put(self, request: Request) -> Response:
        return _write(
            request,
            DefaultAllocationWriteSerializer,
            UpdateAllocationUseCase,
            "Allocation updated.",
        )


class ApprovalSettingsView(APIView):
    permission_classes = [IsHRAdmin]

    @extend_schema(request=ApprovalsWriteSerializer, responses=SettingsReadSerializer)
    def put(self, request: Request) -> Response:
        return _write(
            request, ApprovalsWriteSerializer, UpdateApprovalsUseCase, "Approvals updated."
        )


class HolidayListView(APIView):
    permission_classes = [IsHRAdmin]

    @extend_schema(request=HolidayWriteSerializer, responses=SettingsReadSerializer)
    def post(self, request: Request) -> Response:
        return _write(
            request,
            HolidayWriteSerializer,
            AddHolidayUseCase,
            "Holiday added.",
            status.HTTP_201_CREATED,
        )


class HolidayDetailView(APIView):
    permission_classes = [IsHRAdmin]

    @extend_schema(responses=SettingsReadSerializer)
    def delete(self, request: Request, holiday_id) -> Response:
        try:
            settings = RemoveHolidayUseCase().execute(request.user, holiday_id)
        except USE_CASE_ERRORS as exc:
            return use_case_error_response(exc)
        return success_response(SettingsReadSerializer(settings).data, "Holiday removed.")
