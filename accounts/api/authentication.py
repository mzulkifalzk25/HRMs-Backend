from drf_spectacular.contrib.rest_framework_simplejwt import SimpleJWTScheme
from rest_framework import status
from rest_framework.exceptions import APIException, AuthenticationFailed
from rest_framework_simplejwt.authentication import JWTAuthentication

from accounts.domain.rules import (
    PASSWORD_CHANGE_ALLOWED_PATHS,
    PASSWORD_CHANGE_REQUIRED,
    SESSION_EXPIRED,
    can_sign_in,
)


class PasswordChangeRequired(APIException):
    status_code = status.HTTP_403_FORBIDDEN
    default_detail = PASSWORD_CHANGE_REQUIRED
    default_code = "password_change_required"


class OrganizationJWTAuthentication(JWTAuthentication):
    """Bearer tokens stop working as soon as the account or its organization may not sign in
    (deactivated user, suspended organization, platform superuser)."""

    def authenticate(self, request):
        result = super().authenticate(request)
        if result is not None:
            user = result[0]
            if user.must_change_password and request.path not in PASSWORD_CHANGE_ALLOWED_PATHS:
                raise PasswordChangeRequired()
        return result

    def get_user(self, validated_token):
        user = super().get_user(validated_token)
        if not can_sign_in(user):
            raise AuthenticationFailed(SESSION_EXPIRED)
        return user


class OrganizationJWTScheme(SimpleJWTScheme):
    """OpenAPI: document the custom class as the standard Bearer JWT scheme."""

    target_class = "accounts.api.authentication.OrganizationJWTAuthentication"
    name = "jwtAuth"
