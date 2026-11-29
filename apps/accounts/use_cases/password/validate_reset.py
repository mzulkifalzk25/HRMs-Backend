from django.utils import timezone

from apps.accounts.models import PasswordResetToken
from apps.accounts.queries import find_token, token_status


class ValidateResetTokenUseCase:
    """Returns (status, email): status is valid, invalid, expired or used."""

    def execute(self, raw_token: str) -> tuple[str, str | None]:
        token = find_token(PasswordResetToken, raw_token)
        status = token_status(token, timezone.now())
        return status, token.user.email if status == "valid" and token else None
