import pytest

from employees.tests.helpers import client_for, make_designation, make_employee

pytestmark = pytest.mark.django_db
URL = "/api/v1/designations/"


def test_list_create_update_and_errors():
    hr = make_employee(role="hr_admin")
    held = make_designation(hr.organization, "Engineer")
    hr.designation = held
    hr.save()
    client = client_for(hr)
    rows = client.get(URL).json()["data"]
    assert rows == [{"id": str(held.pk), "title": "Engineer", "status": "active", "headcount": 1}]
    created = client.post(URL, {"title": "Designer"}).json()["data"]
    assert created["headcount"] == 0
    assert client.post(URL, {"title": "designer"}).json()["code"] == "designation_title_taken"
    off = client.patch(f"{URL}{created['id']}/", {"status": "inactive"}).json()["data"]
    assert off["status"] == "inactive"
    employee = make_employee(hr.organization)
    assert client_for(employee).get(URL).status_code == 200
    assert client_for(employee).post(URL, {"title": "X Y"}).status_code == 403
    other = make_designation(make_employee().organization, "Elsewhere")
    assert client.patch(f"{URL}{other.pk}/", {"title": "Mine"}).status_code == 404
