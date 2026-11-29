from django.db import transaction

from accounts.domain.services.users import create_org_user
from accounts.models import User
from shared.tenancy import require_organization


class CreateOrgUserUseCase:
    """HR adds a person: inactive account in HR's organization + invitation email."""

    @transaction.atomic
    def execute(
        self, actor: User, *, email: str, first_name: str, last_name: str, role: str
    ) -> User:
        return create_org_user(
            require_organization(actor),
            email=email,
            first_name=first_name,
            last_name=last_name,
            role=role,
        )
