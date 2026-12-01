"""User management for HR: everyone in HR's own organization, nobody else (404)."""

from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.api.filters.users import OrgUserFilter
from accounts.api.helpers.request_resolvers import get_org_user_or_response
from accounts.api.permissions import IsHRAdmin
from accounts.api.serializers.org_user_read import OrgUserReadSerializer
from accounts.api.serializers.org_user_write import (
    OrgUserCreateWriteSerializer,
    OrgUserUpdateWriteSerializer,
)
from accounts.use_cases.users.create import CreateOrgUserUseCase
from accounts.use_cases.users.deactivate import DeactivateOrgUserUseCase
from accounts.use_cases.users.list import ListOrgUsersUseCase
from accounts.use_cases.users.resend_invitation import ResendInvitationUseCase
from accounts.use_cases.users.update import UpdateOrgUserUseCase
from shared.pagination import StandardPagination
from shared.responses import USE_CASE_ERRORS, success_response, use_case_error_response


class UserListCreateView(APIView):
    permission_classes = [IsHRAdmin]

    @extend_schema(responses=OrgUserReadSerializer(many=True))
    def get(self, request: Request) -> Response:
        try:
            users = ListOrgUsersUseCase().execute(request.user)
        except USE_CASE_ERRORS as exc:
            return use_case_error_response(exc)
        filtered = OrgUserFilter(request.query_params, queryset=users, request=request)
        if not filtered.is_valid():
            return use_case_error_response(ValueError("The filters are not valid."))
        paginator = StandardPagination()
        page = paginator.paginate_queryset(filtered.qs, request, view=self)
        data = OrgUserReadSerializer(page, many=True).data
        return paginator.get_paginated_response(data, message="Users.")

    @extend_schema(request=OrgUserCreateWriteSerializer, responses=OrgUserReadSerializer)
    def post(self, request: Request) -> Response:
        serializer = OrgUserCreateWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            user = CreateOrgUserUseCase().execute(request.user, **serializer.validated_data)
        except USE_CASE_ERRORS as exc:
            return use_case_error_response(exc)
        return success_response(
            OrgUserReadSerializer(user).data,
            "User created. Login credentials were emailed.",
            status.HTTP_201_CREATED,
        )


class UserDetailView(APIView):
    permission_classes = [IsHRAdmin]

    @extend_schema(responses=OrgUserReadSerializer)
    def get(self, request: Request, user_id) -> Response:
        user = get_org_user_or_response(request, user_id)
        if isinstance(user, Response):
            return user
        return success_response(OrgUserReadSerializer(user).data, "User.")

    @extend_schema(request=OrgUserUpdateWriteSerializer, responses=OrgUserReadSerializer)
    def patch(self, request: Request, user_id) -> Response:
        user = get_org_user_or_response(request, user_id)
        if isinstance(user, Response):
            return user
        serializer = OrgUserUpdateWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            user = UpdateOrgUserUseCase().execute(request.user, user, serializer.validated_data)
        except USE_CASE_ERRORS as exc:
            return use_case_error_response(exc)
        return success_response(OrgUserReadSerializer(user).data, "User updated.")


class UserDeactivateView(APIView):
    permission_classes = [IsHRAdmin]

    @extend_schema(request=None, responses=OrgUserReadSerializer)
    def post(self, request: Request, user_id) -> Response:
        user = get_org_user_or_response(request, user_id)
        if isinstance(user, Response):
            return user
        try:
            user = DeactivateOrgUserUseCase().execute(request.user, user)
        except USE_CASE_ERRORS as exc:
            return use_case_error_response(exc)
        return success_response(OrgUserReadSerializer(user).data, "User deactivated.")


class UserResendInvitationView(APIView):
    permission_classes = [IsHRAdmin]

    @extend_schema(request=None, responses=OrgUserReadSerializer)
    def post(self, request: Request, user_id) -> Response:
        user = get_org_user_or_response(request, user_id)
        if isinstance(user, Response):
            return user
        try:
            user = ResendInvitationUseCase().execute(user)
        except USE_CASE_ERRORS as exc:
            return use_case_error_response(exc)
        return success_response(
            OrgUserReadSerializer(user).data, "New login credentials were emailed."
        )
