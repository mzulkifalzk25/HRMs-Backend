from django.db import transaction

from accounts.domain.rules import user_status
from accounts.domain.services.users import deactivate_user
from accounts.models import User
from shared.exceptions import ConflictError, DomainError


class DeactivateOrgUserUseCase:
    """Accounts are deactivated, never deleted (R-008)."""

    @transaction.atomic
    def execute(self, actor: User, user: User) -> User:
        if user.pk == actor.pk:
            raise DomainError("You cannot deactivate your own account.", "cannot_deactivate_self")
        if user_status(user) == "inactive":
            raise ConflictError("This user is already inactive.", "already_inactive")
        return deactivate_user(user)
