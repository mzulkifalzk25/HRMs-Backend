"""Factories and helpers for accounts tests. Fictional data only."""

from datetime import timedelta

import factory
from django.utils import timezone

from accounts.domain.rules import ALL_ROLES
from accounts.models import InvitationToken, PasswordResetToken, User, hash_token
from organizations.tests.helpers import OrganizationFactory

PASSWORD = "Correct-Horse-42"


class UserFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = User
        skip_postgeneration_save = True

    organization = factory.SubFactory(OrganizationFactory)
    email = factory.Sequence(lambda n: f"person{n}@formbaxhr.test")
    first_name = "Test"
    last_name = factory.Sequence(lambda n: f"Person{n}")
    role = "employee"
    is_active = True

    @factory.post_generation
    def password(obj, create, extracted, **kwargs):
        obj.set_password(extracted or PASSWORD)
        if create:
            obj.save()


def make_token(model, user, raw="raw-token", *, expires_in=timedelta(hours=1), used=False):
    return model.objects.create(
        user=user,
        token_hash=hash_token(raw),
        expires_at=timezone.now() + expires_in,
        used_at=timezone.now() if used else None,
    )


def make_reset_token(user, raw="reset-token", **kwargs) -> PasswordResetToken:
    return make_token(PasswordResetToken, user, raw, **kwargs)


def make_invitation(user, raw="invite-token", **kwargs) -> InvitationToken:
    return make_token(InvitationToken, user, raw, **kwargs)


def sign_in(client, user, password=PASSWORD):
    """Logs in through the API; the client keeps the refresh cookie. Returns the access token."""
    response = client.post("/api/v1/auth/login/", {"email": user.email, "password": password})
    assert response.status_code == 200, response.json()
    access = response.json()["data"]["access"]
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")
    return access


ROLES = ALL_ROLES


def emailed_password(mail) -> str:
    """The temporary password from a credentials email."""
    import re

    match = re.search(r"Temporary password: (\S+)", mail.body)
    assert match, mail.body
    return match.group(1)
