import pytest
from django.utils import timezone

from accounts.api.filters.users import OrgUserFilter
from accounts.models import User
from accounts.tests.helpers import UserFactory
from organizations.tests.helpers import OrganizationFactory

pytestmark = pytest.mark.django_db


@pytest.fixture
def people():
    org = OrganizationFactory()
    return {
        "active": UserFactory(organization=org, role="manager", first_name="Imran"),
        "invited": UserFactory(organization=org, role="employee", is_active=False),
        "inactive": UserFactory(
            organization=org, role="employee", is_active=False, deactivated_at=timezone.now()
        ),
    }


def run(params):
    return set(OrgUserFilter(params, queryset=User.api_objects.all()).qs)


def test_filter_by_status(people):
    for status, user in people.items():
        assert run({"status": status}) == {user}


def test_filter_by_role_and_search(people):
    assert run({"role": "manager"}) == {people["active"]}
    assert run({"search": "imr"}) == {people["active"]}
    assert run({"search": people["invited"].email.upper()}) == {people["invited"]}


def test_invalid_filter_values_are_rejected():
    assert not OrgUserFilter({"status": "deleted"}, queryset=User.api_objects.all()).is_valid()
