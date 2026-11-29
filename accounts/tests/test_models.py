import pytest
from django.db import IntegrityError

from accounts.models import User
from accounts.tests.helpers import UserFactory
from organizations.tests.helpers import OrganizationFactory

pytestmark = pytest.mark.django_db


def test_email_is_stored_lowercase_and_is_the_username():
    user = User.objects.create_user(
        "Ali.Demo@FormbaxHR.test",
        "pass-word-1",
        first_name="Ali",
        organization=OrganizationFactory(),
    )
    assert user.email == "ali.demo@formbaxhr.test"
    assert User.USERNAME_FIELD == "email"
    assert user.check_password("pass-word-1")


def test_new_accounts_are_inactive_with_unusable_password_until_invited():
    user = User.objects.create_user(
        "new.hire@formbaxhr.test",
        first_name="New",
        last_name="Hire",
        organization=OrganizationFactory(),
    )
    assert user.is_active is False
    assert user.has_usable_password() is False


def test_superuser_has_no_application_role():
    admin = User.objects.create_superuser("root@formbaxhr.test", "pass-word-1")
    assert admin.is_superuser and admin.is_staff and admin.is_active
    assert admin.role == ""
    assert admin.organization is None


def test_only_the_superuser_may_have_no_organization():
    with pytest.raises(IntegrityError):
        User.objects.create_user("orphan@formbaxhr.test", "pass-word-1", organization=None)


def test_api_objects_excludes_soft_deleted_but_keeps_inactive():
    active = UserFactory()
    invited = UserFactory(is_active=False)
    deleted = UserFactory(is_deleted=True)
    ids = set(User.api_objects.values_list("id", flat=True))
    assert active.id in ids and invited.id in ids
    assert deleted.id not in ids
    assert User.objects.filter(id=deleted.id).exists()


def test_ids_are_uuids_and_full_name():
    user = UserFactory(first_name="Ali", last_name="Demo")
    assert len(str(user.id)) == 36
    assert user.full_name == "Ali Demo"
