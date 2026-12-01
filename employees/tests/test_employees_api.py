import pytest
from django.core import mail

from accounts.tests.helpers import make_invitation
from audit.models import AuditEntry
from employees.models import Employee
from employees.tests.helpers import client_for, make_designation, make_employee
from teams.models import Team

pytestmark = pytest.mark.django_db
URL = "/api/v1/employees/"


@pytest.fixture
def org():
    hr = make_employee(role="hr_admin", first_name="Sana", last_name="Demo")
    organization = hr.organization
    designation = make_designation(organization)
    manager = make_employee(organization, role="manager", first_name="Imran", last_name="Demo")
    return {"hr": hr, "org": organization, "designation": designation, "manager": manager}


def payload(org, **overrides):
    data = {
        "first_name": "Areeba",
        "last_name": "Khan",
        "email": "Areeba.Khan@formbaxhr.test",
        "phone": None,
        "role": "employee",
        "department_id": str(org["hr"].user.department_id),
        "designation_id": str(org["designation"].pk),
        "joining_date": "2026-12-07",
        "manager_ids": [str(org["manager"].pk)],
        "team_ids": [],
        "project_ids": [],
    }
    data.update(overrides)
    return data


def test_create_invites_audits_and_returns_profile(org, django_capture_on_commit_callbacks):
    team = Team.objects.create(
        organization=org["org"], name="Frontend", department=org["hr"].user.department
    )
    client = client_for(org["hr"])
    with django_capture_on_commit_callbacks(execute=True):
        response = client.post(URL, payload(org, team_ids=[str(team.pk)]), format="json")
    assert response.status_code == 201, response.json()
    data = response.json()["data"]
    assert data["status"] == "invited" and data["email"] == "areeba.khan@formbaxhr.test"
    assert data["employee_code"].startswith("EMP-")
    assert data["manager_ids"] == [str(org["manager"].pk)]
    assert data["team_ids"] == [str(team.pk)] and data["phone"] is None
    assert len(mail.outbox) == 1
    entry = AuditEntry.objects.get(action="created")
    assert entry.entity == "employee" and entry.after["Teams"] == "Frontend"


def test_create_validation_errors(org):
    client = client_for(org["hr"])
    taken = client.post(URL, payload(org, email=org["manager"].user.email), format="json")
    assert taken.status_code == 400 and taken.json()["code"] == "email_taken"
    bad_phone = client.post(URL, payload(org, phone="abc"), format="json")
    assert bad_phone.json()["code"] == "validation_error"
    org["designation"].status = "inactive"
    org["designation"].save()
    inactive = client.post(URL, payload(org), format="json")
    assert inactive.json()["code"] == "designation_invalid"


def test_non_hr_cannot_write(org):
    client = client_for(org["manager"])
    assert client.post(URL, payload(org), format="json").status_code == 403
    assert client.patch(f"{URL}{org['hr'].pk}/", {"phone": "+92 300 1111111"}).status_code == 403


def test_patch_changed_fields_audit_and_reporting_loop(org):
    report = make_employee(org["org"], managers=[org["manager"]], first_name="Ali")
    client = client_for(org["hr"])
    response = client.patch(f"{URL}{report.pk}/", {"phone": "+92 300 1111111"}, format="json")
    assert response.status_code == 200 and response.json()["data"]["phone"] == "+92 300 1111111"
    entry = AuditEntry.objects.get(action="updated")
    assert entry.before == {"Phone": "—"} and entry.after == {"Phone": "+92 300 1111111"}
    loop = client.patch(
        f"{URL}{org['manager'].pk}/", {"manager_ids": [str(report.pk)]}, format="json"
    )
    assert loop.status_code == 400 and loop.json()["code"] == "reporting_loop"
    assert "Imran Demo" in loop.json()["message"]
    myself = client.patch(f"{URL}{report.pk}/", {"manager_ids": [str(report.pk)]}, format="json")
    assert myself.json()["code"] == "manager_self"


def test_hr_cannot_change_own_role_or_status(org):
    client = client_for(org["hr"])
    url = f"{URL}{org['hr'].pk}/"
    assert (
        client.patch(url, {"role": "manager"}, format="json").json()["code"]
        == "cannot_change_own_role"
    )
    assert client.patch(url, {"phone": "+92 300 1234567"}, format="json").status_code == 200
    response = client.post(f"{url}deactivate/", {"reason": "Leaving now"}, format="json")
    assert response.json()["code"] == "cannot_deactivate_self"


def test_deactivate_and_activate(org, django_capture_on_commit_callbacks):
    person = make_employee(org["org"])
    client = client_for(org["hr"])
    url = f"{URL}{person.pk}/"
    short = client.post(f"{url}deactivate/", {"reason": "no"}, format="json")
    assert short.status_code == 400
    off = client.post(f"{url}deactivate/", {"reason": "Left the company"}, format="json")
    data = off.json()["data"]
    assert data["status"] == "inactive" and data["deactivation_reason"] == "Left the company"
    assert client.post(f"{url}deactivate/", {"reason": "Again please"}).status_code == 409
    on = client.post(f"{url}activate/")
    assert on.json()["data"]["status"] == "active"
    assert on.json()["data"]["deactivation_reason"] is None
    assert list(AuditEntry.objects.values_list("action", flat=True).order_by("at")) == [
        "deactivated",
        "activated",
    ]
    invited = make_employee(org["org"])  # given access before, never signed in
    invited.user.set_unusable_password()
    invited.user.is_active = False
    invited.user.save()
    make_invitation(invited.user)
    client.post(f"{URL}{invited.pk}/deactivate/", {"reason": "Did not join"})
    with django_capture_on_commit_callbacks(execute=True):
        again = client.post(f"{URL}{invited.pk}/activate/")
    assert again.json()["data"]["status"] == "invited"
    assert len(mail.outbox) == 1  # fresh credentials
    assert "Temporary password:" in mail.outbox[0].body


def test_directory_scope_filters_and_ordering(org):
    a = make_employee(org["org"], managers=[org["manager"]], first_name="Ali", last_name="Zed")
    b = make_employee(org["org"], managers=[org["manager"]], first_name="Bo", last_name="Abe")
    make_employee(org["org"], first_name="Cy", last_name="Out")
    manager_client = client_for(org["manager"])
    rows = manager_client.get(URL, {"ordering": "last_name"}).json()["data"]["results"]
    assert [r["id"] for r in rows] == [str(b.pk), str(a.pk)]
    assert rows[0]["manager_names"] == ["Imran Demo"]
    hr_client = client_for(org["hr"])
    assert hr_client.get(URL).json()["data"]["count"] == 5
    assert hr_client.get(URL, {"search": "zed"}).json()["data"]["count"] == 1
    assert hr_client.get(URL, {"manager": str(org["manager"].pk)}).json()["data"]["count"] == 2
    assert hr_client.get(URL, {"role": "manager"}).json()["data"]["count"] == 1
    assert hr_client.get(URL, {"status": "invited"}).json()["data"]["count"] == 0
    assert hr_client.get(URL, {"page_size": 5000}).status_code == 200
    assert client_for(a).get(URL).status_code == 403


def test_profile_visibility(org):
    report = make_employee(org["org"], managers=[org["manager"]])
    outsider = make_employee(org["org"])
    assert client_for(report).get(f"{URL}{report.pk}/").status_code == 200
    assert client_for(report).get(f"{URL}{outsider.pk}/").status_code == 404
    assert client_for(org["manager"]).get(f"{URL}{report.pk}/").status_code == 200
    assert client_for(org["manager"]).get(f"{URL}{outsider.pk}/").status_code == 404
    other_org = make_employee()
    assert client_for(org["hr"]).get(f"{URL}{other_org.pk}/").status_code == 404


def test_reporting_lines_for_everyone(org):
    person = make_employee(org["org"], managers=[org["manager"]])
    rows = client_for(person).get(f"{URL}reporting-lines/").json()["data"]
    mine = next(r for r in rows if r["id"] == str(person.pk))
    assert mine["manager_ids"] == [str(org["manager"].pk)] and mine["status"] == "active"
    assert len(rows) == Employee.objects.for_org(org["org"]).count()


def test_session_user_shows_code_and_designation(org):
    org["hr"].designation = org["designation"]
    org["hr"].save()
    me = client_for(org["hr"]).get("/api/v1/auth/me/").json()["data"]
    assert me["employee_code"] == org["hr"].employee_code
    assert me["designation"] == "Software Engineer"
