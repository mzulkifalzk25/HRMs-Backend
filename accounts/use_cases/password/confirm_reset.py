from django.db import transaction
from django.utils import timezone

from accounts.domain.services.passwords import set_new_password
from accounts.domain.services.sessions import end_all_sessions
from accounts.domain.services.tokens import consume_token
from accounts.models import PasswordResetToken
from accounts.queries import find_token, require_usable_token


class ConfirmPasswordResetUseCase:
    """Sets the new password, uses up the link and signs out every session."""

    @transaction.atomic
    def execute(self, raw_token: str, password: str) -> None:
        token = require_usable_token(
            find_token(PasswordResetToken, raw_token, for_update=True), timezone.now()
        )
        set_new_password(token.user, password)
        consume_token(token)
        end_all_sessions(token.user)
