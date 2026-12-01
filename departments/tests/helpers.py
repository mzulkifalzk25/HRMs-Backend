"""Factories for departments tests. Fictional data only."""

import factory

from departments.models import Department
from organizations.tests.helpers import OrganizationFactory


class DepartmentFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Department

    organization = factory.SubFactory(OrganizationFactory)
    name = factory.Sequence(lambda n: f"Department {n}")
