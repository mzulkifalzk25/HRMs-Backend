"""Creating, changing and deleting an organization's departments."""

from departments.domain.rules import CODE_TAKEN, IN_USE, NAME_TAKEN, normalize_code
from departments.models import Department
from departments.queries import code_in_use, has_people, name_in_use
from shared.exceptions import ConflictError, DomainError


def _check_unique(organization, name: str | None, code: str | None, exclude_id=None) -> None:
    if name is not None and name_in_use(organization, name, exclude_id):
        raise DomainError(NAME_TAKEN, "department_name_taken")
    if code is not None and code_in_use(organization, code, exclude_id):
        raise DomainError(CODE_TAKEN, "department_code_taken")


def create_department(organization, *, name: str, code: str | None = None) -> Department:
    name, code = name.strip(), normalize_code(code)
    _check_unique(organization, name, code)
    return Department.objects.create(organization=organization, name=name, code=code)


def update_department(department: Department, changes: dict) -> Department:
    """Rename, change the code, or (de)activate. Deactivating keeps people assigned."""
    if "name" in changes:
        changes["name"] = changes["name"].strip()
    if "code" in changes:
        changes["code"] = normalize_code(changes["code"])
    _check_unique(
        department.organization,
        changes.get("name"),
        changes.get("code"),
        exclude_id=department.pk,
    )
    for field, value in changes.items():
        setattr(department, field, value)
    department.save(update_fields=[*changes, "updated_at"])
    return department


def delete_department(department: Department) -> None:
    """Only an empty department can be deleted; otherwise deactivate it."""
    if has_people(department):
        raise ConflictError(IN_USE, "department_in_use")
    department.delete()
