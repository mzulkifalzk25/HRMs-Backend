"""Designations (contract E): everyone reads, HR writes. Lists are not paginated."""

from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.api.permissions import IsAppUser, IsHRAdmin
from employees.api.helpers.request_resolvers import get_designation_or_response
from employees.api.serializers.designation_read import DesignationReadSerializer
from employees.api.serializers.designation_write import (
    DesignationCreateWriteSerializer,
    DesignationUpdateWriteSerializer,
)
from employees.use_cases.designations.manage import (
    CreateDesignationUseCase,
    ListDesignationsUseCase,
    UpdateDesignationUseCase,
)
from shared.responses import USE_CASE_ERRORS, success_response, use_case_error_response


class DesignationListCreateView(APIView):
    def get_permissions(self):
        return [IsAppUser()] if self.request.method == "GET" else [IsHRAdmin()]

    @extend_schema(responses=DesignationReadSerializer(many=True))
    def get(self, request: Request) -> Response:
        try:
            designations = ListDesignationsUseCase().execute(request.user)
        except USE_CASE_ERRORS as exc:
            return use_case_error_response(exc)
        return success_response(
            DesignationReadSerializer(designations, many=True).data, "Designations."
        )

    @extend_schema(request=DesignationCreateWriteSerializer, responses=DesignationReadSerializer)
    def post(self, request: Request) -> Response:
        serializer = DesignationCreateWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            designation = CreateDesignationUseCase().execute(
                request.user, **serializer.validated_data
            )
        except USE_CASE_ERRORS as exc:
            return use_case_error_response(exc)
        return success_response(
            DesignationReadSerializer(designation).data,
            "Designation created.",
            status.HTTP_201_CREATED,
        )


class DesignationDetailView(APIView):
    permission_classes = [IsHRAdmin]

    @extend_schema(request=DesignationUpdateWriteSerializer, responses=DesignationReadSerializer)
    def patch(self, request: Request, designation_id) -> Response:
        designation = get_designation_or_response(request, designation_id)
        if isinstance(designation, Response):
            return designation
        serializer = DesignationUpdateWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            designation = UpdateDesignationUseCase().execute(
                designation, dict(serializer.validated_data)
            )
        except USE_CASE_ERRORS as exc:
            return use_case_error_response(exc)
        return success_response(DesignationReadSerializer(designation).data, "Designation updated.")
