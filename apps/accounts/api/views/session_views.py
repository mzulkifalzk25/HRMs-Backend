"""Sign-in, session refresh, sign-out and the current user (C.3)."""

from drf_spectacular.utils import extend_schema
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from apps.accounts.api.helpers.cookies import clear_refresh_cookie, set_refresh_cookie
from apps.accounts.api.helpers.request_resolvers import (
    get_refresh_cookie,
    get_refresh_cookie_or_response,
)
from apps.accounts.api.serializers.login_write import LoginWriteSerializer
from apps.accounts.api.serializers.session_read import SessionReadSerializer
from apps.accounts.api.serializers.user_read import UserReadSerializer
from apps.accounts.domain.services.sessions import Session
from apps.accounts.use_cases.auth.login import LoginUseCase
from apps.accounts.use_cases.auth.logout import LogoutUseCase
from apps.accounts.use_cases.auth.refresh import RefreshSessionUseCase
from apps.accounts.use_cases.profile.get_current_user import GetCurrentUserUseCase
from apps.core.api.permissions import IsAppUser
from apps.core.api.responses import USE_CASE_ERRORS, success_response, use_case_error_response


def session_response(session: Session, message: str) -> Response:
    data = SessionReadSerializer({"access": session.access, "user": session.user}).data
    return set_refresh_cookie(success_response(data, message), session.refresh)


class LoginView(APIView):
    authentication_classes: list = []
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth"

    @extend_schema(request=LoginWriteSerializer, responses=SessionReadSerializer)
    def post(self, request: Request) -> Response:
        serializer = LoginWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            session = LoginUseCase().execute(**serializer.validated_data)
        except USE_CASE_ERRORS as exc:
            return use_case_error_response(exc)
        return session_response(session, "Signed in.")


class RefreshView(APIView):
    """Reads only the refresh cookie (no body, no Authorization header)."""

    authentication_classes: list = []
    permission_classes = [AllowAny]

    @extend_schema(request=None, responses=SessionReadSerializer)
    def post(self, request: Request) -> Response:
        raw = get_refresh_cookie_or_response(request)
        if isinstance(raw, Response):
            return clear_refresh_cookie(raw)
        try:
            session = RefreshSessionUseCase().execute(raw)
        except USE_CASE_ERRORS as exc:
            return clear_refresh_cookie(use_case_error_response(exc))
        return session_response(session, "Session refreshed.")


class LogoutView(APIView):
    """Works with only the cookie, so an expired access token does not block sign-out."""

    authentication_classes: list = []
    permission_classes = [AllowAny]

    @extend_schema(request=None, responses=None)
    def post(self, request: Request) -> Response:
        LogoutUseCase().execute(get_refresh_cookie(request))
        return clear_refresh_cookie(success_response(None, "Signed out."))


class MeView(APIView):
    permission_classes = [IsAppUser]

    @extend_schema(responses=UserReadSerializer)
    def get(self, request: Request) -> Response:
        try:
            user = GetCurrentUserUseCase().execute(request.user)
        except USE_CASE_ERRORS as exc:
            return use_case_error_response(exc)
        return success_response(UserReadSerializer(user).data, "Current user.")
