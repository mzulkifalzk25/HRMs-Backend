"""Factories for employee tests. Fictional data only."""

import datetime
import itertools

from rest_framework.test import APIClient

from accounts.tests.helpers import UserFactory
from departments.tests.helpers import DepartmentFactory
from employees.models import Designation, Employee
from organizations.tests.helpers import OrganizationFactory

_codes = itertools.count(1)


def make_employee(organization=None, *, role="employee", managers=(), **user_fields) -> Employee:
    """An active person with an account and an employee record."""
    organization = organization or OrganizationFactory()
    user_fields.setdefault("department", DepartmentFactory(organization=organization))
    user = UserFactory(organization=organization, role=role, **user_fields)
    employee = Employee.objects.create(
        user=user,
        organization=organization,
        employee_code=f"T-{next(_codes):05d}",
        joining_date=datetime.date(2024, 1, 1),
    )
    employee.managers.set(managers)
    return employee


def make_designation(organization, title="Software Engineer") -> Designation:
    return Designation.objects.create(organization=organization, title=title)


def client_for(user_or_employee) -> APIClient:
    user = getattr(user_or_employee, "user", user_or_employee)
    client = APIClient()
    client.force_authenticate(user)
    client.user = user
    return client
