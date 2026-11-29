"""Default departments for a new organization (seeded during onboarding)."""

from departments.domain.rules import DEFAULT_DEPARTMENTS
from departments.models import Department


def seed_default_departments(sender, organization, **kwargs) -> None:
    """Receiver of `organization_created`. HR may rename, add to or delete these later."""
    Department.objects.bulk_create(
        Department(organization=organization, name=name) for name in DEFAULT_DEPARTMENTS
    )
