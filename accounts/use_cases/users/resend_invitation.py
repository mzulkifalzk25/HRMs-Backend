from django.db import transaction

from accounts.domain.rules import user_status
from accounts.domain.services.credentials import send_credentials
from accounts.models import User
from shared.exceptions import ConflictError


class ResendInvitationUseCase:
    """New credentials (temporary password) for someone who has not chosen their own password
    yet; the previous temporary password and links stop working."""

    @transaction.atomic
    def execute(self, user: User) -> User:
        if user_status(user) != "invited":
            raise ConflictError("Only invited users can get a new invitation.", "not_invited")
        send_credentials(user)
        return user
