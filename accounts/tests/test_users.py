"""User management by HR: flows, use cases, serializers and validation."""

import re

import pytest
from rest_framework.test import APIClient

from accounts.api.serializers.org_user_read import OrgUserReadSerializer
from accounts.api.serializers.org_user_write import (
    OrgUserCreateWriteSerializer,
    OrgUserUpdateWriteSerializer,
)
from accounts.tests.helpers import UserFactory, emailed_password, sign_in
from accounts.use_cases.users.create import CreateOrgUserUseCase
from accounts.use_cases.users.deactivate import DeactivateOrgUserUseCase
from accounts.use_cases.users.list import ListOrgUsersUseCase
from accounts.use_cases.users.resend_invitation import ResendInvitationUseCase
from accounts.use_cases.users.update import UpdateOrgUserUseCase
from departments.tests.helpers import DepartmentFactory
from shared.exceptions import ConflictError, DomainError

pytestmark = pytest.mark.django_db
USERS = "/api/v1/users"
NEW_PASSWORD = "A-brand-new-passphrase"


def invitation_token(mail) -> str:
    match = re.search(r"/invite\?token=([\w-]+)", mail.body)
    assert match, mail.body
    return match.group(1)


@pytest.fixture
def hr_client():
    client = APIClient()
    hr = UserFactory(role="hr_admin")
    sign_in(client, hr)
    client.hr = hr
    client.department = DepartmentFactory(organization=hr.organization, name="Backend")
    return client


class TestCreateFlow:
    def test_hr_creates_a_user_who_gets_credentials_and_must_change_them(
        self, hr_client, mailoutbox, django_capture_on_commit_callbacks
    ):
        with django_capture_on_commit_callbacks(execute=True):
            response = hr_client.post(
                f"{USERS}/",
                {
                    "email": "New.Hire@formbaxhr.test",
                    "first_name": "New",
                    "last_name": "Hire",
                    "role": "employee",
                    "department_id": str(hr_client.department.id),
                },
            )
        assert response.status_code == 201
        body = response.json()
        assert body["message"] == "User created. Login credentials were emailed."
        assert body["data"]["status"] == "invited"
        assert body["data"]["email"] == "new.hire@formbaxhr.test"
        assert len(mailoutbox) == 1 and mailoutbox[0].to == ["new.hire@formbaxhr.test"]
        assert "Login email: new.hire@formbaxhr.test" in mailoutbox[0].body
        temporary = emailed_password(mailoutbox[0])

        api = APIClient()
        login = api.post(
            "/api/v1/auth/login/", {"email": "new.hire@formbaxhr.test", "password": temporary}
        )
        assert login.status_code == 200
        user = login.json()["data"]["user"]
        assert user["must_change_password"] is True
        api.credentials(HTTP_AUTHORIZATION=f"Bearer {login.json()['data']['access']}")
        assert api.get("/api/v1/auth/me/").status_code == 200
        blocked = api.get("/api/v1/attendance/me/today/")
        assert blocked.status_code == 403
        assert blocked.json()["code"] == "password_change_required"
        changed = api.post(
            "/api/v1/auth/password/change/",
            {"current_password": temporary, "new_password": NEW_PASSWORD},
        )
        assert changed.status_code == 200
        assert changed.json()["data"]["user"]["must_change_password"] is False
        api.credentials(HTTP_AUTHORIZATION=f"Bearer {changed.json()['data']['access']}")
        assert api.get("/api/v1/departments/").status_code == 200
        detail = hr_client.get(f"{USERS}/{user['id']}/").json()["data"]
        assert detail["status"] == "active"

    def test_taken_email_is_400_with_code(self, hr_client):
        other = UserFactory()  # another organization: emails are global
        response = hr_client.post(
            f"{USERS}/",
            {
                "email": other.email,
                "first_name": "A",
                "last_name": "B",
                "role": "employee",
                "department_id": str(hr_client.department.id),
            },
        )
        assert response.status_code == 400
        assert response.json() == {
            "message": "A user with this email already exists.",
            "code": "email_taken",
        }

    def test_invalid_role_is_400(self, hr_client):
        response = hr_client.post(
            f"{USERS}/",
            {"email": "x@formbaxhr.test", "first_name": "A", "last_name": "B", "role": "ceo"},
        )
        assert response.status_code == 400
        assert response.json()["code"] == "validation_error"


class TestManage:
    def test_list_is_paginated_and_only_own_organization(self, hr_client):
        UserFactory(organization=hr_client.hr.organization, role="employee")
        UserFactory()  # other tenant
        body = hr_client.get(f"{USERS}/").json()
        assert body["message"] == "Users."
        assert body["data"]["count"] == 2
        assert {u["email"] for u in body["data"]["results"]} >= {hr_client.hr.email}

    def test_update_names_and_role(self, hr_client):
        user = UserFactory(organization=hr_client.hr.organization, role="employee")
        response = hr_client.patch(f"{USERS}/{user.id}/", {"role": "team_lead"})
        assert response.status_code == 200
        assert response.json()["data"]["role"] == "team_lead"
        empty = hr_client.patch(f"{USERS}/{user.id}/", {})
        assert empty.status_code == 400

    def test_hr_cannot_change_own_role_or_deactivate_self(self, hr_client):
        me = hr_client.hr
        role = hr_client.patch(f"{USERS}/{me.id}/", {"role": "employee"})
        assert role.status_code == 400 and role.json()["code"] == "cannot_change_own_role"
        assert hr_client.patch(f"{USERS}/{me.id}/", {"first_name": "Sana"}).status_code == 200
        off = hr_client.post(f"{USERS}/{me.id}/deactivate/")
        assert off.status_code == 400 and off.json()["code"] == "cannot_deactivate_self"

    def test_deactivate_signs_the_user_out(self, hr_client):
        user = UserFactory(organization=hr_client.hr.organization)
        client = APIClient()
        sign_in(client, user)
        response = hr_client.post(f"{USERS}/{user.id}/deactivate/")
        assert response.status_code == 200
        assert response.json()["data"]["status"] == "inactive"
        assert client.get("/api/v1/auth/me/").status_code == 401
        again = hr_client.post(f"{USERS}/{user.id}/deactivate/")
        assert again.status_code == 409 and again.json()["code"] == "already_inactive"

    def test_resend_invitation_only_for_invited_users(
        self, hr_client, mailoutbox, django_capture_on_commit_callbacks
    ):
        invited = UserFactory(organization=hr_client.hr.organization, is_active=False)
        with django_capture_on_commit_callbacks(execute=True):
            response = hr_client.post(f"{USERS}/{invited.id}/resend-invitation/")
        assert response.status_code == 200
        assert len(mailoutbox) == 1
        active = UserFactory(organization=hr_client.hr.organization)
        refused = hr_client.post(f"{USERS}/{active.id}/resend-invitation/")
        assert refused.status_code == 409 and refused.json()["code"] == "not_invited"

    def test_resent_credentials_replace_the_old_password(
        self, hr_client, mailoutbox, django_capture_on_commit_callbacks
    ):
        invited = UserFactory(organization=hr_client.hr.organization, is_active=False)
        with django_capture_on_commit_callbacks(execute=True):
            first = hr_client.post(f"{USERS}/{invited.id}/resend-invitation/")
            hr_client.post(f"{USERS}/{invited.id}/resend-invitation/")
        assert first.json()["message"] == "New login credentials were emailed."
        old, new = (emailed_password(m) for m in mailoutbox)
        login = "/api/v1/auth/login/"
        assert APIClient().post(login, {"email": invited.email, "password": old}).status_code == 401
        assert APIClient().post(login, {"email": invited.email, "password": new}).status_code == 200


class TestUseCases:
    def test_use_cases_work_inside_the_actor_organization(self):
        hr = UserFactory(role="hr_admin")
        department = DepartmentFactory(organization=hr.organization)
        user = CreateOrgUserUseCase().execute(
            hr,
            email="p@formbaxhr.test",
            first_name="P",
            last_name="Q",
            role="manager",
            department_id=department.id,
        )
        assert user.department == department
        assert user.organization == hr.organization
        assert list(ListOrgUsersUseCase().execute(hr).order_by("email")) == sorted(
            [hr, user], key=lambda u: u.email
        )
        UpdateOrgUserUseCase().execute(hr, user, {"last_name": "R"})
        ResendInvitationUseCase().execute(user)
        DeactivateOrgUserUseCase().execute(hr, user)
        with pytest.raises(ConflictError):
            ResendInvitationUseCase().execute(user)
        with pytest.raises(DomainError):
            DeactivateOrgUserUseCase().execute(hr, hr)

    def test_actor_without_organization_is_refused(self):
        root = UserFactory(organization=None, is_superuser=True, role="")
        with pytest.raises(PermissionError):
            ListOrgUsersUseCase().execute(root)


class TestSerializers:
    def test_read_shape(self):
        data = OrgUserReadSerializer(UserFactory(is_active=False)).data
        assert set(data) == {
            "id",
            "email",
            "first_name",
            "last_name",
            "role",
            "department_id",
            "status",
            "last_login",
            "created_at",
        }
        assert data["status"] == "invited"

    def test_write_validation(self):
        ok = {
            "email": "a@formbaxhr.test",
            "first_name": "A",
            "last_name": "B",
            "role": "employee",
            "department_id": "d0000000-0000-4000-8000-000000000001",
        }
        assert OrgUserCreateWriteSerializer(data=ok).is_valid()
        assert not OrgUserCreateWriteSerializer(data={**ok, "role": "ceo"}).is_valid()
        without_department = {k: v for k, v in ok.items() if k != "department_id"}
        assert not OrgUserCreateWriteSerializer(data=without_department).is_valid()
        assert not OrgUserUpdateWriteSerializer(data={}).is_valid()
        assert OrgUserUpdateWriteSerializer(data={"role": "manager"}).is_valid()


class TestDepartments:
    def test_department_must_be_active_and_in_the_same_organization(self, hr_client):
        payload = {
            "email": "d@formbaxhr.test",
            "first_name": "D",
            "last_name": "E",
            "role": "employee",
        }
        foreign = DepartmentFactory()  # another organization
        inactive = DepartmentFactory(organization=hr_client.hr.organization, status="inactive")
        for department in (foreign, inactive):
            response = hr_client.post(f"{USERS}/", {**payload, "department_id": str(department.id)})
            assert response.status_code == 400
            assert response.json()["code"] == "department_invalid"

    def test_move_a_user_to_another_department(self, hr_client):
        user = UserFactory(organization=hr_client.hr.organization)
        target = DepartmentFactory(organization=hr_client.hr.organization, name="Office Staff")
        response = hr_client.patch(f"{USERS}/{user.id}/", {"department_id": str(target.id)})
        assert response.status_code == 200
        assert response.json()["data"]["department_id"] == str(target.id)
        filtered = hr_client.get(f"{USERS}/", {"department": str(target.id)}).json()["data"]
        assert [u["id"] for u in filtered["results"]] == [str(user.id)]
