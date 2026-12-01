"""Employees (contract D). Directory and profiles are scoped (C.1); writes are HR only."""

from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.api.permissions import IsAppUser, IsHRAdmin
from employees.api.filters.employees import EmployeeFilter
from employees.api.helpers.request_resolvers import get_employee_or_response
from employees.api.serializers.employee_read import (
    EmployeeListItemSerializer,
    EmployeeReadSerializer,
    ReportingLineReadSerializer,
)
from employees.api.serializers.employee_write import (
    CreateAccountsWriteSerializer,
    EmployeeDeactivateWriteSerializer,
    EmployeeWriteSerializer,
)
from employees.use_cases.employees.manage import (
    ActivateEmployeeUseCase,
    CreateAccountsUseCase,
    CreateEmployeeUseCase,
    DeactivateEmployeeUseCase,
    GetEmployeeUseCase,
    ListEmployeesUseCase,
    ListReportingLinesUseCase,
    UpdateEmployeeUseCase,
)
from shared.pagination import ExportPagination
from shared.responses import USE_CASE_ERRORS, success_response, use_case_error_response


class EmployeeListCreateView(APIView):
    def get_permissions(self):
        return [IsAppUser()] if self.request.method == "GET" else [IsHRAdmin()]

    @extend_schema(responses=EmployeeListItemSerializer(many=True))
    def get(self, request: Request) -> Response:
        try:
            employees = ListEmployeesUseCase().execute(request.user)
        except USE_CASE_ERRORS as exc:
            return use_case_error_response(exc)
        filtered = EmployeeFilter(request.query_params, queryset=employees, request=request)
        if not filtered.is_valid():
            return use_case_error_response(ValueError("The filters are not valid."))
        paginator = ExportPagination()
        page = paginator.paginate_queryset(filtered.qs, request, view=self)
        data = EmployeeListItemSerializer(page, many=True).data
        return paginator.get_paginated_response(data, message="Employees.")

    @extend_schema(request=EmployeeWriteSerializer, responses=EmployeeReadSerializer)
    def post(self, request: Request) -> Response:
        serializer = EmployeeWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            employee = CreateEmployeeUseCase().execute(
                request.user, dict(serializer.validated_data)
            )
        except USE_CASE_ERRORS as exc:
            return use_case_error_response(exc)
        return success_response(
            EmployeeReadSerializer(employee).data,
            "Employee created. An invitation email was sent.",
            status.HTTP_201_CREATED,
        )


class EmployeeDetailView(APIView):
    def get_permissions(self):
        return [IsAppUser()] if self.request.method == "GET" else [IsHRAdmin()]

    @extend_schema(responses=EmployeeReadSerializer)
    def get(self, request: Request, employee_id) -> Response:
        try:
            employee = GetEmployeeUseCase().execute(request.user, employee_id)
        except USE_CASE_ERRORS as exc:
            return use_case_error_response(exc)
        return success_response(EmployeeReadSerializer(employee).data, "Employee.")

    @extend_schema(request=EmployeeWriteSerializer, responses=EmployeeReadSerializer)
    def patch(self, request: Request, employee_id) -> Response:
        employee = get_employee_or_response(request, employee_id)
        if isinstance(employee, Response):
            return employee
        serializer = EmployeeWriteSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        try:
            employee = UpdateEmployeeUseCase().execute(
                request.user, employee, dict(serializer.validated_data)
            )
        except USE_CASE_ERRORS as exc:
            return use_case_error_response(exc)
        return success_response(EmployeeReadSerializer(employee).data, "Employee updated.")


class EmployeeDeactivateView(APIView):
    permission_classes = [IsHRAdmin]

    @extend_schema(request=EmployeeDeactivateWriteSerializer, responses=EmployeeReadSerializer)
    def post(self, request: Request, employee_id) -> Response:
        employee = get_employee_or_response(request, employee_id)
        if isinstance(employee, Response):
            return employee
        serializer = EmployeeDeactivateWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            employee = DeactivateEmployeeUseCase().execute(
                request.user, employee, serializer.validated_data["reason"]
            )
        except USE_CASE_ERRORS as exc:
            return use_case_error_response(exc)
        return success_response(EmployeeReadSerializer(employee).data, "Employee deactivated.")


class EmployeeActivateView(APIView):
    permission_classes = [IsHRAdmin]

    @extend_schema(request=None, responses=EmployeeReadSerializer)
    def post(self, request: Request, employee_id) -> Response:
        employee = get_employee_or_response(request, employee_id)
        if isinstance(employee, Response):
            return employee
        try:
            employee = ActivateEmployeeUseCase().execute(request.user, employee)
        except USE_CASE_ERRORS as exc:
            return use_case_error_response(exc)
        return success_response(EmployeeReadSerializer(employee).data, "Employee activated.")


class ReportingLinesView(APIView):
    permission_classes = [IsAppUser]

    @extend_schema(responses=ReportingLineReadSerializer(many=True))
    def get(self, request: Request) -> Response:
        try:
            employees = ListReportingLinesUseCase().execute(request.user)
        except USE_CASE_ERRORS as exc:
            return use_case_error_response(exc)
        return success_response(
            ReportingLineReadSerializer(employees, many=True).data, "Reporting lines."
        )


class CreateAccountsView(APIView):
    """HR creates login accounts (sends invitations) whenever and for whoever they choose."""

    permission_classes = [IsHRAdmin]

    @extend_schema(request=CreateAccountsWriteSerializer, responses=None)
    def post(self, request: Request) -> Response:
        serializer = CreateAccountsWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            result = CreateAccountsUseCase().execute(request.user, **serializer.validated_data)
        except USE_CASE_ERRORS as exc:
            return use_case_error_response(exc)
        count = len(result["invited"])
        return success_response(result, f"{count} invitation{'' if count == 1 else 's'} sent.")
