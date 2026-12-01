from django.db.models import QuerySet

from accounts.models import User
from accounts.queries import org_users
from shared.tenancy import require_organization


class ListOrgUsersUseCase:
    """Accounts of the caller's organization only."""

    def execute(self, actor: User) -> QuerySet[User]:
        return org_users(require_organization(actor))
