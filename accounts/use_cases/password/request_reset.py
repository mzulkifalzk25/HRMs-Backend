from django.conf import settings
from django.db import transaction

from accounts.domain.notifications.emails import send_password_reset_email
from accounts.domain.rules import can_sign_in
from accounts.domain.services.tokens import issue_token
from accounts.models import PasswordResetToken
from accounts.queries import find_user_by_email


class RequestPasswordResetUseCase:
    """Emails a reset link to active accounts. The caller learns nothing (no enumeration)."""

    @transaction.atomic
    def execute(self, email: str) -> None:
        user = find_user_by_email(email)
        if not can_sign_in(user):
            return
        assert user is not None
        raw = issue_token(PasswordResetToken, user, settings.PASSWORD_RESET_TOKEN_LIFETIME)
        transaction.on_commit(lambda: send_password_reset_email(user, raw))
