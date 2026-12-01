"""Departments (contract E): everyone reads, HR writes. Lists are not paginated."""

from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.api.permissions import IsAppUser, IsHRAdmin
from departments.api.helpers.request_resolvers import get_department_or_response
from departments.api.serializers.department_read import DepartmentReadSerializer
from departments.api.serializers.department_write import (
    DepartmentCreateWriteSerializer,
    DepartmentUpdateWriteSerializer,
)
from departments.use_cases.departments.create import CreateDepartmentUseCase
from departments.use_cases.departments.delete import DeleteDepartmentUseCase
from departments.use_cases.departments.list import ListDepartmentsUseCase
from departments.use_cases.departments.update import UpdateDepartmentUseCase
from shared.responses import USE_CASE_ERRORS, success_response, use_case_error_response


class DepartmentListCreateView(APIView):
    def get_permissions(self):
        return [IsAppUser()] if self.request.method == "GET" else [IsHRAdmin()]

    @extend_schema(responses=DepartmentReadSerializer(many=True))
    def get(self, request: Request) -> Response:
        try:
            departments = ListDepartmentsUseCase().execute(request.user)
        except USE_CASE_ERRORS as exc:
            return use_case_error_response(exc)
        return success_response(
            DepartmentReadSerializer(departments, many=True).data, "Departments."
        )

    @extend_schema(request=DepartmentCreateWriteSerializer, responses=DepartmentReadSerializer)
    def post(self, request: Request) -> Response:
        serializer = DepartmentCreateWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            department = CreateDepartmentUseCase().execute(
                request.user, **serializer.validated_data
            )
        except USE_CASE_ERRORS as exc:
            return use_case_error_response(exc)
        return success_response(
            DepartmentReadSerializer(department).data,
            "Department created.",
            status.HTTP_201_CREATED,
        )


class DepartmentDetailView(APIView):
    permission_classes = [IsHRAdmin]

    @extend_schema(request=DepartmentUpdateWriteSerializer, responses=DepartmentReadSerializer)
    def patch(self, request: Request, department_id) -> Response:
        department = get_department_or_response(request, department_id)
        if isinstance(department, Response):
            return department
        serializer = DepartmentUpdateWriteSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        try:
            department = UpdateDepartmentUseCase().execute(
                department, dict(serializer.validated_data)
            )
        except USE_CASE_ERRORS as exc:
            return use_case_error_response(exc)
        return success_response(DepartmentReadSerializer(department).data, "Department updated.")

    @extend_schema(responses=None)
    def delete(self, request: Request, department_id) -> Response:
        department = get_department_or_response(request, department_id)
        if isinstance(department, Response):
            return department
        try:
            DeleteDepartmentUseCase().execute(department)
        except USE_CASE_ERRORS as exc:
            return use_case_error_response(exc)
        return success_response(None, "Department deleted.")
