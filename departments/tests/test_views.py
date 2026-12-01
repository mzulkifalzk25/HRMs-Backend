import pytest
from rest_framework.test import APIClient

from accounts.tests.helpers import UserFactory, sign_in
from departments.tests.helpers import DepartmentFactory

pytestmark = pytest.mark.django_db
URL = "/api/v1/departments/"


@pytest.fixture
def hr_client():
    client = APIClient()
    client.hr = UserFactory(role="hr_admin")
    sign_in(client, client.hr)
    return client


def test_list_is_a_plain_array_with_headcount(hr_client):
    department = DepartmentFactory(organization=hr_client.hr.organization, name="Backend")
    UserFactory(organization=department.organization, department=department)
    body = hr_client.get(URL).json()
    assert body["message"] == "Departments."
    assert body["data"] == [
        {
            "id": str(department.id),
            "name": "Backend",
            "code": None,
            "status": "active",
            "headcount": 1,
        }
    ]


def test_create_update_deactivate_and_delete(hr_client):
    created = hr_client.post(URL, {"name": "Platform", "code": "plt"})
    assert created.status_code == 201
    data = created.json()["data"]
    assert data["code"] == "PLT" and data["status"] == "active"
    url = f"{URL}{data['id']}/"
    renamed = hr_client.patch(url, {"name": "Platform Engineering"})
    assert renamed.json()["data"]["name"] == "Platform Engineering"
    off = hr_client.patch(url, {"status": "inactive"})
    assert off.json()["data"]["status"] == "inactive"
    deleted = hr_client.delete(url)
    assert deleted.status_code == 200 and deleted.json() == {
        "message": "Department deleted.",
        "data": None,
    }
    assert hr_client.patch(url, {"name": "Gone"}).status_code == 404


def test_errors_have_codes(hr_client):
    DepartmentFactory(organization=hr_client.hr.organization, name="Backend")
    taken = hr_client.post(URL, {"name": "backend"})
    assert taken.status_code == 400 and taken.json()["code"] == "department_name_taken"
    invalid = hr_client.post(URL, {"name": "B"})
    assert invalid.status_code == 400 and invalid.json()["code"] == "validation_error"


def test_delete_with_people_is_409(hr_client):
    department = DepartmentFactory(organization=hr_client.hr.organization)
    UserFactory(organization=department.organization, department=department)
    response = hr_client.delete(f"{URL}{department.id}/")
    assert response.status_code == 409
    assert response.json()["code"] == "department_in_use"
