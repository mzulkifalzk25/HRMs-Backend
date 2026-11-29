import pytest

from accounts.tests.helpers import UserFactory
from departments.domain.rules import DEFAULT_DEPARTMENTS, normalize_code
from departments.domain.services.defaults import seed_default_departments
from departments.domain.services.departments import (
    create_department,
    delete_department,
    update_department,
)
from departments.models import Department
from departments.tests.helpers import DepartmentFactory
from organizations.tests.helpers import OrganizationFactory
from shared.exceptions import ConflictError, DomainError

pytestmark = pytest.mark.django_db


def test_normalize_code():
    assert normalize_code(" eng-1 ") == "ENG-1"
    assert normalize_code("") is None and normalize_code(None) is None


def test_create_trims_and_uppercases():
    department = create_department(OrganizationFactory(), name="  Backend ", code="be")
    assert (department.name, department.code) == ("Backend", "BE")


@pytest.mark.parametrize(
    ("kwargs", "code"),
    [
        ({"name": "backend"}, "department_name_taken"),
        ({"name": "New", "code": "be"}, "department_code_taken"),
    ],
)
def test_create_rejects_duplicates(kwargs, code):
    existing = DepartmentFactory(name="Backend", code="BE")
    with pytest.raises(DomainError) as error:
        create_department(existing.organization, **kwargs)
    assert error.value.code == code


def test_update_renames_recodes_and_deactivates_keeping_people():
    department = DepartmentFactory(name="Backend")
    person = UserFactory(organization=department.organization, department=department)
    update_department(department, {"name": "Platform", "code": "", "status": "inactive"})
    department.refresh_from_db()
    assert (department.name, department.code, department.status) == ("Platform", None, "inactive")
    person.refresh_from_db()
    assert person.department == department


def test_update_to_an_existing_name_is_refused():
    department = DepartmentFactory(name="Backend")
    DepartmentFactory(organization=department.organization, name="Frontend")
    with pytest.raises(DomainError):
        update_department(department, {"name": "FRONTEND"})


def test_delete_only_empty_departments():
    department = DepartmentFactory()
    UserFactory(organization=department.organization, department=department)
    with pytest.raises(ConflictError) as error:
        delete_department(department)
    assert error.value.code == "department_in_use"
    empty = DepartmentFactory()
    delete_department(empty)
    assert not Department.objects.filter(pk=empty.pk).exists()


def test_seed_default_departments():
    org = OrganizationFactory()
    seed_default_departments(sender=None, organization=org)
    names = list(Department.objects.for_org(org).values_list("name", flat=True))
    assert sorted(names) == sorted(DEFAULT_DEPARTMENTS)
    assert set(DEFAULT_DEPARTMENTS) == {
        "Frontend",
        "Backend",
        "Project Management",
        "Management",
        "Office Staff",
    }
