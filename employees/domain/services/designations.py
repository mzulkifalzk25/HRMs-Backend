"""An organization's job titles. Deactivated, never deleted (contract E)."""

from employees.models import Designation
from employees.queries import title_in_use
from shared.exceptions import DomainError

TITLE_TAKEN = "A designation with this title already exists."


def create_designation(organization, *, title: str) -> Designation:
    title = title.strip()
    if title_in_use(organization, title):
        raise DomainError(TITLE_TAKEN, "designation_title_taken")
    return Designation.objects.create(organization=organization, title=title)


def update_designation(designation: Designation, changes: dict) -> Designation:
    if "title" in changes:
        changes["title"] = changes["title"].strip()
        if title_in_use(designation.organization, changes["title"], exclude_id=designation.pk):
            raise DomainError(TITLE_TAKEN, "designation_title_taken")
    for field, value in changes.items():
        setattr(designation, field, value)
    designation.save(update_fields=[*changes, "updated_at"])
    return designation
