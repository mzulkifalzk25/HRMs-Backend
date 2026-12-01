from zoneinfo import ZoneInfo

import pytest

from organizations.models import OrganizationStatus
from organizations.tests.helpers import OrganizationFactory

pytestmark = pytest.mark.django_db


def test_defaults_status_and_zone():
    org = OrganizationFactory(name="Formbax Demo")
    assert str(org) == "Formbax Demo"
    assert org.status == OrganizationStatus.ACTIVE and org.is_active
    assert org.timezone == "Asia/Karachi" and org.zone == ZoneInfo("Asia/Karachi")
    org.status = OrganizationStatus.SUSPENDED
    assert not org.is_active
