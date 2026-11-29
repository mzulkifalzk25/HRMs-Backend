import pytest
from rest_framework.test import APIClient

from accounts.domain.rules import ALL_ROLES
from accounts.tests.helpers import UserFactory, sign_in
from departments.tests.helpers import DepartmentFactory

pytestmark = pytest.mark.django_db
URL = "/api/v1/departments/"
NON_HR = [role for role in ALL_ROLES if role != "hr_admin"]


def client_for(role):
    client = APIClient()
    user = UserFactory(role=role)
    sign_in(client, user)
    return client, user


@pytest.mark.parametrize("role", ALL_ROLES)
def test_every_role_can_list(role):
    client, user = client_for(role)
    DepartmentFactory(organization=user.organization)
    response = client.get(URL)
    assert response.status_code == 200 and len(response.json()["data"]) == 1


@pytest.mark.parametrize("role", NON_HR)
def test_only_hr_writes(role):
    client, user = client_for(role)
    department = DepartmentFactory(organization=user.organization)
    for response in (
        client.post(URL, {"name": "New"}),
        client.patch(f"{URL}{department.id}/", {"name": "Renamed"}),
        client.delete(f"{URL}{department.id}/"),
    ):
        assert response.status_code == 403
        assert response.json()["code"] == "permission_denied"


def test_hr_writes():
    client, user = client_for("hr_admin")
    department = DepartmentFactory(organization=user.organization)
    assert client.post(URL, {"name": "New"}).status_code == 201
    assert client.patch(f"{URL}{department.id}/", {"name": "Renamed"}).status_code == 200
    assert client.delete(f"{URL}{department.id}/").status_code == 200


@pytest.mark.parametrize(
    ("method", "path"), [("get", ""), ("post", ""), ("patch", "{id}/"), ("delete", "{id}/")]
)
def test_anonymous_is_401(method, path):
    department = DepartmentFactory()
    response = getattr(APIClient(), method)(URL + path.format(id=department.id), {})
    assert response.status_code == 401
