import pytest

from accounts.domain.rules import user_status
from accounts.models import User
from accounts.tests.helpers import UserFactory
from organizations.domain.services.seeding import organization_created
from organizations.models import Organization
from organizations.use_cases.onboarding.create import CreateOrganizationUseCase
from organizations.use_cases.onboarding.resend_hr_invitation import ResendHrInvitationUseCase
from shared.exceptions import DomainError

pytestmark = pytest.mark.django_db

ONBOARD = {
    "name": "Formbax Demo",
    "contact_email": "contact@formbax.test",
    "timezone": "Asia/Karachi",
    "hr_email": "sana.demo@formbax.test",
    "hr_first_name": "Sana",
    "hr_last_name": "Demo",
}


def test_creates_organization_and_invited_hr(mailoutbox, django_capture_on_commit_callbacks):
    with django_capture_on_commit_callbacks(execute=True):
        result = CreateOrganizationUseCase().execute(**ONBOARD)
    hr = result.hr_user
    assert result.organization.slug == "formbax-demo"
    assert hr.organization == result.organization and hr.role == "hr_admin"
    assert user_status(hr) == "invited" and hr.must_change_password
    assert len(mailoutbox) == 1
    assert "Login email: sana.demo@formbax.test" in mailoutbox[0].body
    assert "Temporary password: " in mailoutbox[0].body


def test_is_all_or_nothing(mailoutbox, django_capture_on_commit_callbacks):
    UserFactory(email="sana.demo@formbax.test")
    with django_capture_on_commit_callbacks(execute=True), pytest.raises(DomainError) as error:
        CreateOrganizationUseCase().execute(**ONBOARD)
    assert error.value.code == "email_taken"
    assert not Organization.objects.filter(slug="formbax-demo").exists()
    assert mailoutbox == []


def test_a_failing_seed_receiver_rolls_everything_back():
    def broken(sender, organization, **kwargs):
        raise RuntimeError("seed failed")

    organization_created.connect(broken)
    try:
        with pytest.raises(RuntimeError):
            CreateOrganizationUseCase().execute(**ONBOARD)
    finally:
        organization_created.disconnect(broken)
    assert not Organization.objects.exists()
    assert not User.objects.filter(email="sana.demo@formbax.test").exists()


def test_resend_hr_invitation_only_to_pending_hr(mailoutbox, django_capture_on_commit_callbacks):
    with django_capture_on_commit_callbacks(execute=True):
        org = CreateOrganizationUseCase().execute(**ONBOARD).organization
    UserFactory(organization=org, role="hr_admin")  # already active
    with django_capture_on_commit_callbacks(execute=True):
        assert ResendHrInvitationUseCase().execute(org) == 1
    assert len(mailoutbox) == 2
