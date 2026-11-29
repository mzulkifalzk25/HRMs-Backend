from rest_framework.exceptions import AuthenticationFailed
from rest_framework_simplejwt.authentication import JWTAuthentication

from accounts.domain.rules import SESSION_EXPIRED, can_sign_in


class OrganizationJWTAuthentication(JWTAuthentication):
    """Bearer tokens stop working as soon as the account or its organization may not sign in
    (deactivated user, suspended organization, platform superuser)."""

    def get_user(self, validated_token):
        user = super().get_user(validated_token)
        if not can_sign_in(user):
            raise AuthenticationFailed(SESSION_EXPIRED)
        return user
