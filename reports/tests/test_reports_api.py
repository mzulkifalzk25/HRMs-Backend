from datetime import date

import pytest

from attendance.tests.helpers import at, freeze
from employees.tests.helpers import client_for, make_employee
from leave.models import LeaveRequest
from teams.models import Team

pytestmark = pytest.mark.django_db
TODAY = date(2026, 11, 25)
RANGE = {"from": "2026-11-01", "to": "2026-11-30"}


@pytest.fixture
def org(monkeypatch):
    hr = make_employee(role="hr_admin")
    manager = make_employee(hr.organization, role="manager", first_name="Imran")
    ali = make_employee(hr.organization, managers=[manager], first_name="Ali", last_name="Demo")
    other = make_employee(hr.organization, first_name="Zed", last_name="Out")
    team = Team.objects.create(
        organization=hr.organization, name="Frontend", department=ali.user.department
    )
    team.members.set([ali])
    for day, hh, mm in ((date(2026, 11, 24), 9, 20), (date(2026, 11, 25), 9, 0)):
        freeze(monkeypatch, at(day, hh, mm))
        client_for(ali).post("/api/v1/attendance/me/check-in/")
    freeze(monkeypatch, at(date(2026, 11, 24), 18, 0))
    # the 24th stays open, so it is incomplete on the 25th
    freeze(monkeypatch, at(TODAY, 12, 0))
    LeaveRequest.objects.create(
        organization=hr.organization,
        employee=ali,
        leave_type="casual",
        start_date=date(2026, 11, 30),
        end_date=date(2026, 12, 1),
        requested_days=2,
        reason="Trip",
        submitted_at=at(TODAY, 9, 0),
        routed_to="managers",
        status="approved",
    )
    return {"hr": hr, "manager": manager, "ali": ali, "other": other, "team": team}


def test_attendance_report_scope_and_values(org):
    data = client_for(org["manager"]).get("/api/v1/reports/attendance/", RANGE).json()["data"]
    assert data["summary"] == {
        "people": 1,
        "days_recorded": 2,
        "late_days": 1,
        "incomplete_days": 1,
        "average_worked_ms": 0,
    }
    assert data["by_day"] == [
        {"date": "2026-11-24", "present": 1, "late": 1},
        {"date": "2026-11-25", "present": 1, "late": 0},
    ]
    assert data["late_arrivals"][0]["check_in_at"].endswith("+05:00")
    hr = client_for(org["hr"]).get("/api/v1/reports/attendance/", RANGE).json()["data"]
    assert hr["summary"]["people"] == 3  # everyone except the caller
    team = (
        client_for(org["hr"])
        .get("/api/v1/reports/attendance/", {**RANGE, "team": str(org["team"].pk)})
        .json()["data"]
    )
    assert team["summary"]["people"] == 1
    assert client_for(org["ali"]).get("/api/v1/reports/attendance/", RANGE).status_code == 403
    assert client_for(org["hr"]).get("/api/v1/reports/attendance/").status_code == 400


def test_leave_employees_and_departments_reports(org):
    hr = client_for(org["hr"])
    leave = hr.get("/api/v1/reports/leave/", RANGE).json()["data"]
    casual = next(t for t in leave["by_type"] if t["leave_type"] == "casual")
    assert casual["approved_days"] == 1  # only 30 Nov is inside the range
    ali = next(e for e in leave["by_employee"] if e["name"] == "Ali Demo")
    assert ali["approved_days"] == {"medical_sick": 0, "casual": 1, "annual": 0}
    assert ali["remaining"] == {"medical_sick": 7, "casual": 7, "annual": 7}
    manager_view = client_for(org["manager"]).get("/api/v1/reports/leave/", RANGE).json()["data"]
    assert manager_view["by_employee"][0]["remaining"] is None
    employees = hr.get("/api/v1/reports/employees/", {"from": "2024-01-01", "to": "2024-12-31"})
    data = employees.json()["data"]
    assert data["total"] == 3 and len(data["joiners"]) == 3
    assert {"label": "Employee", "count": 2} in data["by_role"]
    departments = hr.get("/api/v1/reports/departments/", RANGE).json()["data"]
    ali_dept = next(
        d for d in departments if d["department_id"] == str(org["ali"].user.department_id)
    )
    assert ali_dept["headcount"] == 1 and ali_dept["teams"] == [{"name": "Frontend", "members": 1}]
    assert ali_dept["days_recorded"] == 2 and ali_dept["approved_leave_days"] == 1


@pytest.mark.django_db(transaction=True)
def test_leave_report_works_outside_a_test_transaction():
    """Regression: the HR leave report creates first allocations with row locks, which need
    the request to run in a transaction (pytest's wrapping transaction hid this)."""
    hr = make_employee(role="hr_admin")
    make_employee(hr.organization)
    response = client_for(hr).get("/api/v1/reports/leave/", RANGE)
    assert response.status_code == 200, response.json()
