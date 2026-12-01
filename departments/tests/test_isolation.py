"""Organization A never sees or changes organization B's departments (404)."""

import uuid

import pytest
from rest_framework.test import APIClient

from accounts.tests.helpers import UserFactory, sign_in
from departments.models import Department
from departments.tests.helpers import DepartmentFactory

pytestmark = pytest.mark.django_db
URL = "/api/v1/departments/"


@pytest.fixture
def setup():
    client = APIClient()
    hr_a = UserFactory(role="hr_admin")
    sign_in(client, hr_a)
    theirs = DepartmentFactory(name="Secret Lab")
    return client, hr_a, theirs


def test_list_has_only_own_departments(setup):
    client, hr_a, _ = setup
    mine = DepartmentFactory(organization=hr_a.organization)
    ids = [d["id"] for d in client.get(URL).json()["data"]]
    assert ids == [str(mine.id)]


@pytest.mark.parametrize(("method", "payload"), [("patch", {"name": "Hacked"}), ("delete", None)])
def test_other_organizations_departments_are_not_found(setup, method, payload):
    client, _, theirs = setup
    response = getattr(client, method)(f"{URL}{theirs.id}/", payload)
    assert response.status_code == 404
    assert response.json()["code"] == "department_not_found"
    assert Department.objects.get(pk=theirs.pk).name == "Secret Lab"


def test_guessed_ids_are_not_found(setup):
    client, _, _ = setup
    assert client.patch(f"{URL}{uuid.uuid4()}/", {"name": "X"}).status_code == 404


def test_same_name_is_allowed_in_another_organization(setup):
    client, _, theirs = setup
    assert client.post(URL, {"name": theirs.name}).status_code == 201
