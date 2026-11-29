from django.db import transaction

from accounts.domain.services.users import update_org_user
from accounts.models import User
from shared.exceptions import DomainError


class UpdateOrgUserUseCase:
    """Names and role. HR cannot change their own role (D-084, Q-ORG-05)."""

    @transaction.atomic
    def execute(self, actor: User, user: User, changes: dict[str, str]) -> User:
        if user.pk == actor.pk and changes.get("role", user.role) != user.role:
            raise DomainError(
                "You cannot change your own role. Ask another HR administrator.",
                "cannot_change_own_role",
            )
        return update_org_user(user, changes)
