from django.db import transaction
from django.db.models import Q

from accounts.domain.services.credentials import send_credentials
from accounts.models import Role
from accounts.queries import org_users
from organizations.models import Organization


class ResendHrInvitationUseCase:
    """New credentials for the organization's HR Administrators who have not chosen their own
    password yet.

    Returns how many were sent. (HR resends credentials for other people themselves.)
    """

    @transaction.atomic
    def execute(self, organization: Organization) -> int:
        pending = org_users(organization).filter(
            Q(is_active=False) | Q(must_change_password=True),
            role=Role.HR_ADMIN,
            deactivated_at__isnull=True,
        )
        for user in pending:
            send_credentials(user)
        return len(pending)
