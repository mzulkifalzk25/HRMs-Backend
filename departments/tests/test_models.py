import pytest
from django.db import IntegrityError, transaction

from departments.models import Department
from departments.tests.helpers import DepartmentFactory
from organizations.tests.helpers import OrganizationFactory

pytestmark = pytest.mark.django_db


def test_defaults():
    department = DepartmentFactory(name="Backend")
    assert (
        str(department) == "Backend" and department.status == "active" and department.code is None
    )


def test_name_is_unique_per_organization_ignoring_case():
    first = DepartmentFactory(name="Backend")
    with pytest.raises(IntegrityError), transaction.atomic():
        DepartmentFactory(organization=first.organization, name="BACKEND")
    DepartmentFactory(name="Backend")  # another organization may reuse it


def test_code_is_unique_per_organization_when_set():
    org = OrganizationFactory()
    DepartmentFactory(organization=org, code=None)
    DepartmentFactory(organization=org, code=None)  # several without a code
    DepartmentFactory(organization=org, code="ENG")
    with pytest.raises(IntegrityError), transaction.atomic():
        DepartmentFactory(organization=org, code="ENG")
    assert Department.objects.for_org(org).count() == 3
