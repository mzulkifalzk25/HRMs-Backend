import pytest

from accounts.tests.helpers import UserFactory
from departments.tests.helpers import DepartmentFactory
from departments.use_cases.departments.create import CreateDepartmentUseCase
from departments.use_cases.departments.delete import DeleteDepartmentUseCase
from departments.use_cases.departments.list import ListDepartmentsUseCase
from departments.use_cases.departments.update import UpdateDepartmentUseCase

pytestmark = pytest.mark.django_db


def test_use_cases_work_in_the_actor_organization():
    hr = UserFactory(role="hr_admin")
    DepartmentFactory()  # another organization
    created = CreateDepartmentUseCase().execute(hr, name="Backend", code="be")
    assert created.organization == hr.organization and created.headcount == 0
    assert list(ListDepartmentsUseCase().execute(hr)) == [created]
    updated = UpdateDepartmentUseCase().execute(created, {"name": "Platform"})
    assert updated.name == "Platform"
    DeleteDepartmentUseCase().execute(updated)
    assert list(ListDepartmentsUseCase().execute(hr)) == []


def test_list_needs_an_organization():
    root = UserFactory(organization=None, is_superuser=True, role="")
    with pytest.raises(PermissionError):
        ListDepartmentsUseCase().execute(root)
