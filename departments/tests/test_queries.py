import pytest

from accounts.tests.helpers import UserFactory
from departments.queries import (
    code_in_use,
    get_assignable_department,
    get_department,
    has_people,
    name_in_use,
    org_departments,
)
from departments.tests.helpers import DepartmentFactory
from shared.exceptions import DomainError, NotFoundError

pytestmark = pytest.mark.django_db


def test_headcount_counts_only_active_people():
    department = DepartmentFactory()
    org = department.organization
    UserFactory(organization=org, department=department)
    UserFactory(organization=org, department=department, is_active=False)  # invited
    UserFactory(organization=org, department=department, is_deleted=True)
    assert org_departments(org).get(pk=department.pk).headcount == 1


def test_get_department_never_crosses_organizations():
    mine, theirs = DepartmentFactory(), DepartmentFactory()
    assert get_department(mine.organization, mine.id) == mine
    with pytest.raises(NotFoundError):
        get_department(mine.organization, theirs.id)


def test_assignable_department_must_be_active_and_own():
    active = DepartmentFactory()
    org = active.organization
    inactive = DepartmentFactory(organization=org, status="inactive")
    assert get_assignable_department(org, active.id) == active
    for department_id in (inactive.id, DepartmentFactory().id):
        with pytest.raises(DomainError) as error:
            get_assignable_department(org, department_id)
        assert error.value.code == "department_invalid"


def test_name_and_code_checks_are_per_organization():
    department = DepartmentFactory(name="Backend", code="BE")
    org = department.organization
    assert name_in_use(org, " backend ") and code_in_use(org, "BE")
    assert not name_in_use(org, "Backend", exclude_id=department.id)
    assert not name_in_use(DepartmentFactory().organization, "Backend")


def test_has_people_counts_everyone_assigned():
    department = DepartmentFactory()
    assert not has_people(department)
    UserFactory(organization=department.organization, department=department, is_active=False)
    assert has_people(department)
