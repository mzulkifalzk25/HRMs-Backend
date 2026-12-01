import io
from datetime import date

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from openpyxl import Workbook

from attendance.models import AttendanceRecord
from attendance.tests.helpers import at, freeze
from audit.models import AuditEntry
from employees.models import Employee
from employees.tests.helpers import client_for, make_designation, make_employee
from leave.models import LeaveLedgerEntry, LeaveRequest
from notifications.models import Notification

pytestmark = pytest.mark.django_db
URL = "/api/v1/imports/"
TODAY = date(2026, 11, 25)


def xlsx(rows, name="data.xlsx") -> SimpleUploadedFile:
    workbook = Workbook()
    sheet = workbook.active
    for row in rows:
        sheet.append(row)
    buffer = io.BytesIO()
    workbook.save(buffer)
    return SimpleUploadedFile(name, buffer.getvalue(), content_type="application/octet-stream")


@pytest.fixture(autouse=True)
def _env(monkeypatch, settings, tmp_path):
    settings.MEDIA_ROOT = str(tmp_path)
    freeze(monkeypatch, at(TODAY, 10, 0))


@pytest.fixture
def org():
    hr = make_employee(role="hr_admin", first_name="Sana", last_name="Demo")
    make_designation(hr.organization, "Software Engineer")
    manager = make_employee(hr.organization, role="manager", email="imran@formbaxhr.test")
    return {"hr": hr, "manager": manager, "client": client_for(hr)}


def upload(client, import_type, rows):
    return client.post(URL, {"type": import_type, "file": xlsx(rows)}, format="multipart")


def test_upload_checks_files(org):
    client = org["client"]
    bad = SimpleUploadedFile("notes.txt", b"hello")
    assert (
        client.post(URL, {"type": "employees", "file": bad}, format="multipart").json()["code"]
        == "file_invalid"
    )
    fake = SimpleUploadedFile("fake.xlsx", b"not really excel")
    assert (
        client.post(URL, {"type": "employees", "file": fake}, format="multipart").json()["code"]
        == "file_invalid"
    )
    header_only = upload(client, "employees", [["First name"]])
    assert header_only.json()["code"] == "file_empty"
    assert client_for(org["manager"]).get(URL).status_code == 403


def test_employee_import_dry_run_then_execute_once(org, django_capture_on_commit_callbacks):
    client = org["client"]
    department = org["hr"].user.department
    rows = [
        [
            "First name",
            "Last name",
            "Email",
            "Role",
            "Department",
            "Job title",
            "Joining date",
            "Mobile",
            "Managers",
        ],
        [
            "Areeba",
            "Khan",
            "areeba@formbaxhr.test",
            "Employee",
            department.name,
            "Software Engineer",
            "2026-12-07",
            "",
            "imran@formbaxhr.test",
        ],
        [
            "Again",
            "Khan",
            "AREEBA@formbaxhr.test",
            "Employee",
            department.name,
            "Software Engineer",
            "2026-12-07",
            "",
            "",
        ],
        ["Bad", "Row", "not-an-email", "Wizard", "Nope", "Software Engineer", "07/12/2026", "", ""],
        [
            "Imran",
            "Demo",
            "imran@formbaxhr.test",
            "Manager",
            department.name,
            "Software Engineer",
            "2024-01-01",
            "+92 321 7654321",
            "",
        ],
    ]
    created = upload(client, "employees", rows)
    assert created.status_code == 201, created.json()
    job = created.json()["data"]
    assert job["status"] == "uploaded" and job["total_rows"] == 4 and job["sample_data"] is False
    assert job["columns"][0] == "First name" and job["preview_rows"][0][0] == "Areeba"
    url = f"{URL}{job['id']}/"
    assert client.post(f"{url}execute/").json()["code"] == "dry_run_required"
    mapping = {
        "firstName": "First name",
        "lastName": "Last name",
        "email": "Email",
        "role": "Role",
        "department": "Department",
        "designation": "Job title",
        "joiningDate": "Joining date",
        "phone": "Mobile",
        "managerEmails": "Managers",
    }
    bad_mapping = client.post(
        f"{url}dry-run/", {"mapping": {**mapping, "email": None}}, format="json"
    )
    assert bad_mapping.json()["code"] == "mapping_invalid"
    assert "Work email" in bad_mapping.json()["message"]
    run = client.post(
        f"{url}dry-run/", {"mapping": mapping, "update_existing": False}, format="json"
    ).json()["data"]
    assert run["job"]["status"] == "validated"
    assert [r["action"] for r in run["rows"]] == ["create", "skip", "error", "skip"]
    assert run["rows"][3]["changes"]["Designation"][1] == "Software Engineer"
    assert run["job"]["summary"] == {"create": 1, "update": 0, "skip": 2, "error": 1}
    assert Employee.objects.filter(user__email="areeba@formbaxhr.test").count() == 0
    assert client.get(f"{url}rows/").json()["data"][2]["row"] == 4
    run = client.post(
        f"{url}dry-run/", {"mapping": mapping, "update_existing": True}, format="json"
    ).json()["data"]
    assert [r["action"] for r in run["rows"]] == ["create", "skip", "error", "update"]
    with django_capture_on_commit_callbacks(execute=True):
        done = client.post(f"{url}execute/").json()["data"]
    assert done["job"]["status"] == "completed" and done["job"]["executed_at"]
    new = Employee.objects.get(user__email="areeba@formbaxhr.test")
    assert list(new.managers.all()) == [org["manager"]]
    assert Employee.objects.get(pk=org["manager"].pk).phone == "+92 321 7654321"
    entry = AuditEntry.objects.get(action="imported")
    assert entry.after["Created"] == "1" and entry.after["Updated"] == "1"
    assert client.post(f"{url}execute/").json()["code"] == "already_executed"
    assert client.post(f"{url}dry-run/", {"mapping": mapping}, format="json").json()["code"] == (
        "already_executed"
    )


def test_attendance_and_leave_imports(org):
    client = org["client"]
    person = org["manager"]
    code = person.employee_code
    att = upload(
        client,
        "attendance",
        [
            ["Code", "Date", "In", "Out"],
            [code, "2026-11-24", "09:20", "18:00"],
            [code, "2026-11-25", "09:00", ""],
            ["NOPE-1", "2026-11-24", "09:00", ""],
        ],
    ).json()["data"]
    mapping = {"employeeCode": "Code", "date": "Date", "checkIn": "In", "checkOut": "Out"}
    assert (
        client.post(
            f"{URL}{att['id']}/dry-run/",
            {"mapping": mapping, "update_existing": True},
            format="json",
        ).json()["code"]
        == "update_not_allowed"
    )
    run = client.post(f"{URL}{att['id']}/dry-run/", {"mapping": mapping}, format="json").json()
    assert [r["action"] for r in run["data"]["rows"]] == ["create", "error", "error"]
    client.post(f"{URL}{att['id']}/execute/")
    record = AttendanceRecord.objects.get(employee=person, date=date(2026, 11, 24))
    assert record.check_in_status == "late" and record.duration_ms == 31200000

    history = upload(
        client,
        "leave_history",
        [
            ["Code", "Type", "From", "To"],
            [code, "Casual", "2026-11-02", "2026-11-03"],
            [code, "Sick", "2026-11-03", "2026-11-04"],
            [code, "Annual", "2026-11-09", "2026-11-20"],
        ],
    ).json()["data"]
    mapping = {"employeeCode": "Code", "leaveType": "Type", "startDate": "From", "endDate": "To"}
    client.post(f"{URL}{history['id']}/dry-run/", {"mapping": mapping}, format="json")
    done = client.post(f"{URL}{history['id']}/execute/").json()["data"]
    assert [r["action"] for r in done["rows"]] == ["create", "skip", "error"]
    request = LeaveRequest.objects.get(employee=person)
    assert request.status == "approved" and request.requested_days == 2
    assert LeaveLedgerEntry.objects.filter(kind="deduction").count() == 1
    assert not Notification.objects.filter(source_type="leave_request").exists()

    balances = upload(
        client,
        "leave_balances",
        [
            ["Code", "Type", "Year", "Days"],
            [code, "Casual", "2026", "10"],
            [code, "Casual", "2026", "1"],
        ],
    ).json()["data"]
    mapping = {"employeeCode": "Code", "leaveType": "Type", "year": "Year", "allocated": "Days"}
    run = client.post(f"{URL}{balances['id']}/dry-run/", {"mapping": mapping}, format="json")
    assert [r["action"] for r in run.json()["data"]["rows"]] == ["skip", "skip"]
    client.post(
        f"{URL}{balances['id']}/dry-run/",
        {"mapping": mapping, "update_existing": True},
        format="json",
    )
    done = client.post(f"{URL}{balances['id']}/execute/").json()["data"]
    assert done["rows"][0]["action"] == "update"
    adjustment = LeaveLedgerEntry.objects.get(kind="adjustment")
    assert adjustment.days == 3 and adjustment.reason == "Imported opening balance (10 days)"
    assert len(client.get(URL).json()["data"]) == 3
