import pytest

from employees.tests.helpers import client_for, make_employee
from teams.models import Team

pytestmark = pytest.mark.django_db
URL = "/api/v1/projects/"


def test_create_update_role_checks_and_errors():
    hr = make_employee(role="hr_admin")
    org = hr.organization
    spm = make_employee(org, role="senior_pm")
    apm = make_employee(org, role="associate_pm")
    team = Team.objects.create(organization=org, name="Frontend", department=hr.user.department)
    client = client_for(hr)
    body = {
        "name": "Payroll Portal Revamp",
        "code": "ppr",
        "senior_pm_id": str(spm.pk),
        "associate_pm_id": str(apm.pk),
        "team_ids": [str(team.pk)],
    }
    created = client.post(URL, body, format="json")
    assert created.status_code == 201
    project = created.json()["data"]
    assert project["code"] == "PPR" and project["team_ids"] == [str(team.pk)]
    assert client.post(URL, body, format="json").json()["code"] == "project_code_taken"
    url = f"{URL}{project['id']}/"
    wrong = client.patch(url, {"senior_pm_id": str(apm.pk)}, format="json")
    assert wrong.status_code == 400 and wrong.json()["code"] == "senior_pm_invalid"
    assert client.patch(url, {"associate_pm_id": str(spm.pk)}, format="json").json()["code"] == (
        "associate_pm_invalid"
    )
    team.status = "inactive"
    team.save()
    assert client.patch(url, {"team_ids": [str(team.pk)]}, format="json").json()["code"] == (
        "team_invalid"
    )
    assert client.post(URL, {**body, "code": "x"}, format="json").status_code == 400
    assert client.patch(url, {"status": "inactive"}).json()["data"]["status"] == "inactive"
    assert client_for(spm).post(URL, body, format="json").status_code == 403
