"""Seeding hook for a new organization.

Apps that own per-organization defaults connect a receiver to `organization_created`; it runs
inside the onboarding transaction, so a failure rolls the whole onboarding back. The departments
app uses it to create the default departments (Frontend, Backend, Project Management,
Management, Office Staff), which HR can rename, add to or delete.
"""

from django.dispatch import Signal

from organizations.models import Organization

organization_created = Signal()  # kwargs: organization


def seed_organization_defaults(organization: Organization) -> None:
    organization_created.send(sender=Organization, organization=organization)
