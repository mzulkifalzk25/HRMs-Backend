"""HR employee-record sheet import and one-click accounts. Fictional data only."""

import datetime

import pytest
from django.core import mail

from audit.models import AuditEntry
from employees.models import Designation, Employee
from employees.tests.helpers import client_for, make_designation, make_employee
from imports.tests.test_imports_api import xlsx

pytestmark = pytest.mark.django_db
URL = "/api/v1/employees/import/"
HEADER = [
    "s",
    "Full Name",
    "Emp.ID",
    "Confidential Doc",
    "Designation",
    "ID Card No",
    "Assigned Email",
    "Status",
    "Joining date",
    "Permanent Date",
    "Probation/Permanent",
    "Address",
    "Bank Details",
    None,
    None,
]
JOINED = datetime.datetime(2024, 3, 4)


def sheet():
    return [
        HEADER,
        [
            1,
            "Ayesha Noor Khan",
            501,
            "secret",
            "Jr.Backend Developer",
            3520112345671,
            "ayesha@example.test",
            "Active",
            JOINED,
            None,
            "Permanent",
            "Somewhere",
            None,
        ],
        [
            2,
            "Bilal",
            502,
            None,
            "Jr. backend developer",
            None,
            "bilal@example.test",
            "active",
            JOINED,
            None,
            "intern",
            None,
            None,
        ],
        [
            3,
            "Kashif Ali",
            None,
            None,
            "Office Boy",
            None,
            None,
            "Active",
            JOINED,
            None,
            None,
            None,
            None,
        ],
        [
            4,
            "Dua Raza",
            504,
            None,
            "SQA Engineer",
            None,
            "dua@example.test",
            "Left",
            None,
            None,
            None,
            None,
            None,
        ],
        [
            5,
            "Ehsan Malik",
            505,
            None,
            "SQA Engineer",
            None,
            "ehsan@example.test",
            "Resigned",
            JOINED,
            None,
            None,
            None,
            None,
        ],
        [
            6,
            "Existing Person",
            506,
            None,
            "SQA Engineer",
            None,
            "existing@example.test",
            "Active",
            JOINED,
            None,
            None,
            None,
            None,
        ],
    ]


@pytest.fixture
def hr(settings, tmp_path):
    settings.MEDIA_ROOT = str(tmp_path)
    person = make_employee(role="hr_admin")
    make_designation(person.organization, "SQA Engineer")
    make_employee(person.organization, email="existing@example.test")
    return person


def post(client, rows, **extra):
    return client.post(
        URL, {"file": xlsx(rows, "Employee's Record.xlsx"), **extra}, format="multipart"
    )


def test_dry_run_changes_nothing_and_reports_every_row(hr):
    before = Employee.objects.count()
    response = post(client_for(hr), sheet(), dry_run="true")
    assert response.status_code == 200, response.json()
    data = response.json()["data"]
    assert data["dry_run"] is True
    assert [r["action"] for r in data["rows"]] == [
        "create",
        "create",
        "error",
        "error",
        "create",
        "skip",
    ]
    assert data["summary"] == {"create": 3, "skip": 1, "error": 2, "designations_created": 1}
    assert "Email is missing" in data["rows"][2]["messages"][0]
    assert data["rows"][3]["messages"] == ["Joining date is missing."]
    assert Employee.objects.count() == before
    assert not Designation.objects.filter(title__icontains="backend").exists()
    assert not AuditEntry.objects.exists()


def test_import_creates_records_without_accounts(hr, django_capture_on_commit_callbacks):
    client = client_for(hr)
    with django_capture_on_commit_callbacks(execute=True):
        response = post(client, sheet())
    assert response.status_code == 201
    assert len(mail.outbox) == 0  # no invitations on import
    ayesha = Employee.objects.get(user__email="ayesha@example.test")
    assert (ayesha.user.first_name, ayesha.user.last_name) == ("Ayesha", "Noor Khan")
    assert ayesha.employee_code == "501" and ayesha.joining_date == datetime.date(2024, 3, 4)
    bilal = Employee.objects.get(user__email="bilal@example.test")
    assert bilal.user.last_name == "" and bilal.designation == ayesha.designation
    assert Designation.objects.filter(title="Jr.Backend Developer").count() == 1
    ehsan = Employee.objects.get(user__email="ehsan@example.test")
    assert ehsan.user.deactivated_at is not None
    assert ehsan.deactivation_reason == "Imported with status “Resigned”"
    profile = client.get(f"/api/v1/employees/{ayesha.pk}/").json()["data"]
    assert profile["account"] == "none" and profile["status"] == "invited"
    none = client.get("/api/v1/employees/", {"account": "none"}).json()["data"]
    assert {r["email"] for r in none["results"]} == {
        "ayesha@example.test",
        "bilal@example.test",
        "ehsan@example.test",
    }
    assert AuditEntry.objects.filter(action="imported").count() == 1
    assert AuditEntry.objects.filter(action="created").count() == 3
    again = post(client, sheet()).json()["data"]
    assert again["summary"]["create"] == 0 and again["summary"]["skip"] == 4


def test_one_click_accounts_for_chosen_people_or_everyone(hr, django_capture_on_commit_callbacks):
    client = client_for(hr)
    post(client, sheet())
    ayesha = Employee.objects.get(user__email="ayesha@example.test")
    ehsan = Employee.objects.get(user__email="ehsan@example.test")
    with django_capture_on_commit_callbacks(execute=True):
        one = client.post(
            "/api/v1/employees/accounts/",
            {"employee_ids": [str(ayesha.pk), str(ehsan.pk)]},
            format="json",
        )
    data = one.json()["data"]
    assert data["invited"] == [str(ayesha.pk)]
    assert data["skipped"][0]["reason"].startswith("This employee is inactive")
    assert [m.to for m in mail.outbox] == [["ayesha@example.test"]]
    assert "Temporary password:" in mail.outbox[0].body
    assert Employee.objects.get(pk=ayesha.pk).user.must_change_password
    profile = client.get(f"/api/v1/employees/{ayesha.pk}/").json()["data"]
    assert profile["account"] == "invited"
    with django_capture_on_commit_callbacks(execute=True):
        everyone = client.post(
            "/api/v1/employees/accounts/", {"all_without_account": True}, format="json"
        ).json()["data"]
    assert len(everyone["invited"]) == 1  # Bilal; Ayesha already invited, Ehsan inactive
    again = client.post(
        "/api/v1/employees/accounts/", {"employee_ids": [str(ayesha.pk)]}, format="json"
    ).json()["data"]
    assert again["invited"] == [] and "already sent" in again["skipped"][0]["reason"]
    resent = client.post(
        "/api/v1/employees/accounts/",
        {"employee_ids": [str(ayesha.pk)], "resend": True},
        format="json",
    )
    assert resent.json()["data"]["invited"] == [str(ayesha.pk)]
    assert client.post("/api/v1/employees/accounts/", {}, format="json").status_code == 400


def test_permissions_columns_and_defaults(hr):
    manager = make_employee(hr.organization, role="manager")
    assert post(client_for(manager), sheet()).status_code == 403
    assert (
        client_for(manager)
        .post("/api/v1/employees/accounts/", {"all_without_account": True}, format="json")
        .status_code
        == 403
    )
    missing = post(client_for(hr), [["Name", "Designation"], ["A B", "X"]])
    assert missing.json()["code"] == "columns_missing"
    department = hr.user.department
    post(client_for(hr), sheet(), department_id=str(department.pk))
    assert Employee.objects.get(user__email="ayesha@example.test").user.department == department
