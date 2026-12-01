"""Factories for organizations tests. Fictional data only."""

import factory

from organizations.models import Organization


class OrganizationFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Organization

    name = factory.Sequence(lambda n: f"Demo Company {n}")
    slug = factory.Sequence(lambda n: f"demo-company-{n}")
    contact_email = factory.Sequence(lambda n: f"contact{n}@formbaxhr.test")
