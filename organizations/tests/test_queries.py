import pytest

from organizations.queries import slug_in_use
from organizations.tests.helpers import OrganizationFactory

pytestmark = pytest.mark.django_db


def test_slug_in_use_ignores_case():
    OrganizationFactory(slug="formbax")
    assert slug_in_use("FORMBAX")
    assert not slug_in_use("other")
