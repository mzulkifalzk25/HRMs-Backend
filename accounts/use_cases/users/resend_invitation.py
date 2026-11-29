from django.db import transaction

from accounts.domain.rules import user_status
from accounts.domain.services.invitations import invite_user
from accounts.models import User
from shared.exceptions import ConflictError


class ResendInvitationUseCase:
    """A new 72-hour link for someone who has not set a password yet; older links stop working."""

    @transaction.atomic
    def execute(self, user: User) -> User:
        if user_status(user) != "invited":
            raise ConflictError("Only invited users can get a new invitation.", "not_invited")
        invite_user(user)
        return user
