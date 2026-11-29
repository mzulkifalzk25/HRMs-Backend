from django.db import transaction

from accounts.domain.services.invitations import invite_user
from accounts.models import Role
from accounts.queries import org_users
from organizations.models import Organization


class ResendHrInvitationUseCase:
    """New invitation links for the organization's HR Administrators who have not signed up yet.

    Returns how many were sent. (HR resends invitations for other people themselves.)
    """

    @transaction.atomic
    def execute(self, organization: Organization) -> int:
        pending = org_users(organization).filter(
            role=Role.HR_ADMIN, is_active=False, deactivated_at__isnull=True
        )
        for user in pending:
            invite_user(user)
        return len(pending)
