import pytest

from organizations.domain.rules import is_valid_timezone
from organizations.domain.services.organizations import create_organization
from organizations.domain.services.seeding import organization_created, seed_organization_defaults
from organizations.tests.helpers import OrganizationFactory
from shared.exceptions import DomainError

pytestmark = pytest.mark.django_db


def test_timezone_rule():
    assert is_valid_timezone("Asia/Karachi")
    assert not is_valid_timezone("Mars/Olympus")


def test_create_organization_slugifies_the_name():
    org = create_organization(
        name="Formbax Demo Ltd", contact_email="HR@Formbax.test", timezone="Asia/Karachi"
    )
    assert org.slug == "formbax-demo-ltd" and org.contact_email == "hr@formbax.test"


@pytest.mark.parametrize(
    ("kwargs", "code"),
    [
        ({"name": "Taken"}, "slug_taken"),
        ({"name": "!!!"}, "slug_invalid"),
        ({"name": "Fine", "timezone": "Mars/Olympus"}, "timezone_invalid"),
    ],
)
def test_create_organization_rejects(kwargs, code):
    OrganizationFactory(slug="taken")
    with pytest.raises(DomainError) as error:
        create_organization(**{"contact_email": "a@b.test", "timezone": "Asia/Karachi", **kwargs})
    assert error.value.code == code


def test_seeding_hook_sends_organization_created():
    org = OrganizationFactory()
    received = []

    def receiver(sender, organization, **kwargs):
        received.append(organization)

    organization_created.connect(receiver)
    try:
        seed_organization_defaults(org)
    finally:
        organization_created.disconnect(receiver)
    assert received == [org]
