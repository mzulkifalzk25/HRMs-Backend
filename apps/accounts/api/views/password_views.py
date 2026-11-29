"""Password change (signed in) and the forgot/reset password flow (C.3)."""

from drf_spectacular.utils import extend_schema
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from apps.accounts.api.helpers.cookies import clear_refresh_cookie
from apps.accounts.api.serializers.password_change_write import PasswordChangeWriteSerializer
from apps.accounts.api.serializers.password_reset_write import (
    PasswordResetRequestWriteSerializer,
)
from apps.accounts.api.serializers.session_read import SessionReadSerializer
from apps.accounts.api.serializers.token_read import TokenStatusReadSerializer
from apps.accounts.api.serializers.token_write import (
    TokenPasswordWriteSerializer,
    TokenWriteSerializer,
)
from apps.accounts.api.views.session_views import session_response
from apps.accounts.use_cases.password.change import ChangePasswordUseCase
from apps.accounts.use_cases.password.confirm_reset import ConfirmPasswordResetUseCase
from apps.accounts.use_cases.password.request_reset import RequestPasswordResetUseCase
from apps.accounts.use_cases.password.validate_reset import ValidateResetTokenUseCase
from apps.core.api.permissions import IsAppUser
from apps.core.api.responses import USE_CASE_ERRORS, success_response, use_case_error_response


class PasswordChangeView(APIView):
    permission_classes = [IsAppUser]

    @extend_schema(request=PasswordChangeWriteSerializer, responses=SessionReadSerializer)
    def post(self, request: Request) -> Response:
        serializer = PasswordChangeWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            session = ChangePasswordUseCase().execute(request.user, **serializer.validated_data)
        except USE_CASE_ERRORS as exc:
            return use_case_error_response(exc)
        return session_response(session, "Password changed. Other sessions were signed out.")


class PasswordResetRequestView(APIView):
    authentication_classes: list = []
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth"

    @extend_schema(request=PasswordResetRequestWriteSerializer, responses=None)
    def post(self, request: Request) -> Response:
        serializer = PasswordResetRequestWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        RequestPasswordResetUseCase().execute(serializer.validated_data["email"])
        return success_response(
            None, "If an account exists for this email, a reset link has been sent."
        )


class PasswordResetValidateView(APIView):
    authentication_classes: list = []
    permission_classes = [AllowAny]

    @extend_schema(request=TokenWriteSerializer, responses=TokenStatusReadSerializer)
    def post(self, request: Request) -> Response:
        serializer = TokenWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        status, email = ValidateResetTokenUseCase().execute(serializer.validated_data["token"])
        data = TokenStatusReadSerializer({"status": status, "email": email}).data
        return success_response(data, "Reset link checked.")


class PasswordResetConfirmView(APIView):
    authentication_classes: list = []
    permission_classes = [AllowAny]

    @extend_schema(request=TokenPasswordWriteSerializer, responses=None)
    def post(self, request: Request) -> Response:
        serializer = TokenPasswordWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            data = serializer.validated_data
            ConfirmPasswordResetUseCase().execute(data["token"], data["password"])
        except USE_CASE_ERRORS as exc:
            return use_case_error_response(exc)
        return clear_refresh_cookie(success_response(None, "Password updated. Please sign in."))
