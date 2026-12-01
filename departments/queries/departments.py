"""Read-only department access, always scoped to one organization."""

from django.db.models import Count, Q, QuerySet

from accounts.models import User
from departments.models import Department, DepartmentStatus
from shared.exceptions import DomainError, NotFoundError


def org_departments(organization) -> QuerySet[Department]:
    """With `headcount`: active people assigned to each department."""
    return Department.objects.for_org(organization).annotate(
        headcount=Count("users", filter=Q(users__is_active=True, users__is_deleted=False))
    )


def get_department(organization, department_id) -> Department:
    """Guard: a department of this organization, or NotFoundError (other tenants look missing)."""
    department = org_departments(organization).filter(pk=department_id).first()
    if department is None:
        raise NotFoundError("The requested department was not found.", "department_not_found")
    return department


def get_assignable_department(organization, department_id) -> Department:
    """Guard for assigning people: an active department of this organization."""
    department = Department.objects.for_org(organization).filter(pk=department_id).first()
    if department is None or department.status != DepartmentStatus.ACTIVE:
        raise DomainError("Choose an active department.", "department_invalid")
    return department


def name_in_use(organization, name: str, exclude_id=None) -> bool:
    found = Department.objects.for_org(organization).filter(name__iexact=name.strip())
    return found.exclude(pk=exclude_id).exists() if exclude_id else found.exists()


def code_in_use(organization, code: str, exclude_id=None) -> bool:
    found = Department.objects.for_org(organization).filter(code=code)
    return found.exclude(pk=exclude_id).exists() if exclude_id else found.exists()


def has_people(department: Department) -> bool:
    """Anyone assigned, whatever their status (deleting would orphan them)."""
    return User.objects.filter(department=department).exists()
