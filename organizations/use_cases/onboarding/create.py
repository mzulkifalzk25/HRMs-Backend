from dataclasses import dataclass

from django.db import transaction

from accounts.domain.services.users import create_org_user
from accounts.models import Role, User
from organizations.domain.services.organizations import create_organization
from organizations.domain.services.seeding import seed_organization_defaults
from organizations.models import Organization


@dataclass(frozen=True)
class Onboarding:
    organization: Organization
    hr_user: User


class CreateOrganizationUseCase:
    """Platform superuser onboards a customer: organization + its first HR Administrator.

    All or nothing. The HR user gets an email with the login email and a temporary password
    after the transaction commits; no password is ever set or sent by the platform.
    """

    @transaction.atomic
    def execute(
        self,
        *,
        name: str,
        contact_email: str,
        timezone: str,
        hr_email: str,
        hr_first_name: str,
        hr_last_name: str,
        slug: str = "",
    ) -> Onboarding:
        organization = create_organization(
            name=name, slug=slug, contact_email=contact_email, timezone=timezone
        )
        hr_user = create_org_user(
            organization,
            email=hr_email,
            first_name=hr_first_name,
            last_name=hr_last_name,
            role=Role.HR_ADMIN,
        )
        seed_organization_defaults(organization)
        return Onboarding(organization=organization, hr_user=hr_user)
