"""Read-only designation access, scoped to one organization."""

from django.db.models import Count, Q, QuerySet

from employees.models import Designation, DesignationStatus
from shared.exceptions import DomainError, NotFoundError


def org_designations(organization) -> QuerySet[Designation]:
    """With `headcount`: active people holding each designation."""
    return Designation.objects.for_org(organization).annotate(
        headcount=Count(
            "employees",
            filter=Q(employees__user__is_active=True, employees__user__is_deleted=False),
        )
    )


def get_designation(organization, designation_id) -> Designation:
    designation = org_designations(organization).filter(pk=designation_id).first()
    if designation is None:
        raise NotFoundError("The requested designation was not found.", "designation_not_found")
    return designation


def get_assignable_designation(organization, designation_id) -> Designation:
    designation = Designation.objects.for_org(organization).filter(pk=designation_id).first()
    if designation is None or designation.status != DesignationStatus.ACTIVE:
        raise DomainError("Choose an active designation.", "designation_invalid")
    return designation


def title_in_use(organization, title: str, exclude_id=None) -> bool:
    found = Designation.objects.for_org(organization).filter(title__iexact=title.strip())
    return found.exclude(pk=exclude_id).exists() if exclude_id else found.exists()
