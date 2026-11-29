"""Invited employees set their first password (C.3, D-043)."""

from drf_spectacular.utils import extend_schema
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.api.serializers.token_read import TokenStatusReadSerializer
from apps.accounts.api.serializers.token_write import (
    TokenPasswordWriteSerializer,
    TokenWriteSerializer,
)
from apps.accounts.use_cases.invitations.accept import AcceptInvitationUseCase
from apps.accounts.use_cases.invitations.validate import ValidateInvitationUseCase
from apps.core.api.responses import USE_CASE_ERRORS, success_response, use_case_error_response


class InvitationValidateView(APIView):
    authentication_classes: list = []
    permission_classes = [AllowAny]

    @extend_schema(request=TokenWriteSerializer, responses=TokenStatusReadSerializer)
    def post(self, request: Request) -> Response:
        serializer = TokenWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        status, email = ValidateInvitationUseCase().execute(serializer.validated_data["token"])
        data = TokenStatusReadSerializer({"status": status, "email": email}).data
        return success_response(data, "Invitation checked.")


class InvitationAcceptView(APIView):
    authentication_classes: list = []
    permission_classes = [AllowAny]

    @extend_schema(request=TokenPasswordWriteSerializer, responses=None)
    def post(self, request: Request) -> Response:
        serializer = TokenPasswordWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            data = serializer.validated_data
            AcceptInvitationUseCase().execute(data["token"], data["password"])
        except USE_CASE_ERRORS as exc:
            return use_case_error_response(exc)
        return success_response(None, "Password set. You can now sign in.")
