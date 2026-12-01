import pytest

from employees.tests.helpers import client_for, make_employee

pytestmark = pytest.mark.django_db
URL = "/api/v1/teams/"


def test_create_update_membership_and_errors():
    hr = make_employee(role="hr_admin")
    lead = make_employee(hr.organization, role="team_lead")
    member = make_employee(hr.organization)
    department_id = str(hr.user.department_id)
    client = client_for(hr)
    body = {
        "name": "Frontend",
        "department_id": department_id,
        "team_lead_id": str(lead.pk),
        "member_ids": [str(member.pk)],
    }
    created = client.post(URL, body, format="json")
    assert created.status_code == 201
    team = created.json()["data"]
    assert team["member_ids"] == [str(member.pk)] and team["status"] == "active"
    assert [str(t.pk) for t in member.teams.all()] == [team["id"]]
    assert client.post(URL, {**body, "name": "frontend"}, format="json").json()["code"] == (
        "team_name_taken"
    )
    url = f"{URL}{team['id']}/"
    cleared = client.patch(url, {"member_ids": [], "team_lead_id": None}, format="json")
    assert cleared.json()["data"]["member_ids"] == []
    assert cleared.json()["data"]["team_lead_id"] is None
    assert client.patch(url, {"status": "inactive"}).json()["data"]["status"] == "inactive"
    foreign = make_employee()
    bad = client.patch(url, {"member_ids": [str(foreign.pk)]}, format="json")
    assert bad.json()["code"] == "team_member_invalid"
    assert client_for(member).get(URL).status_code == 200
    assert client_for(member).post(URL, body, format="json").status_code == 403
