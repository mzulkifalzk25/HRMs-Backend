from django.db import transaction

from accounts.domain.services.users import create_org_user
from accounts.models import User
from departments.queries import get_assignable_department
from shared.tenancy import require_organization


class CreateOrgUserUseCase:
    """HR adds a person to one active department: inactive account + invitation email."""

    @transaction.atomic
    def execute(
        self,
        actor: User,
        *,
        email: str,
        first_name: str,
        last_name: str,
        role: str,
        department_id,
    ) -> User:
        organization = require_organization(actor)
        return create_org_user(
            organization,
            email=email,
            first_name=first_name,
            last_name=last_name,
            role=role,
            department=get_assignable_department(organization, department_id),
        )
