from datetime import date

import pytest

from attendance.tests.helpers import at, freeze
from audit.domain.services.entries import record
from employees.tests.helpers import client_for, make_employee
from projects.models import Project
from teams.models import Team

pytestmark = pytest.mark.django_db
TODAY = date(2026, 11, 25)


@pytest.fixture
def org(monkeypatch):
    freeze(monkeypatch, at(TODAY, 9, 30))
    hr = make_employee(role="hr_admin")
    o = hr.organization
    manager = make_employee(o, role="manager")
    lead = make_employee(o, role="team_lead", managers=[manager])
    spm = make_employee(o, role="senior_pm")
    apm = make_employee(o, role="associate_pm")
    ali = make_employee(o, managers=[manager], first_name="Ali", last_name="Demo")
    team = Team.objects.create(
        organization=o, name="Frontend", department=ali.user.department, team_lead=lead
    )
    team.members.set([ali])
    project = Project.objects.create(
        organization=o, name="Portal", code="P1", senior_pm=spm, associate_pm=apm
    )
    project.teams.set([team])
    client_for(ali).post("/api/v1/attendance/me/check-in/")
    return {"hr": hr, "manager": manager, "lead": lead, "spm": spm, "apm": apm, "ali": ali}


SLUGS = {
    "hr": "hr",
    "manager": "manager",
    "spm": "senior-pm",
    "apm": "associate-pm",
    "lead": "team-lead",
    "ali": "employee",
}


def test_each_dashboard_only_for_its_role(org):
    for who, slug in SLUGS.items():
        assert client_for(org[who]).get(f"/api/v1/dashboard/{slug}/").status_code == 200, who
    assert client_for(org["ali"]).get("/api/v1/dashboard/hr/").status_code == 403
    assert client_for(org["hr"]).get("/api/v1/dashboard/employee/").status_code == 403
    assert client_for(org["hr"]).get("/api/v1/dashboard/nope/").status_code == 403


def test_dashboard_contents(org):
    record(org["hr"].user, "created", "employee", org["ali"].pk, "Ali Demo")
    hr = client_for(org["hr"]).get("/api/v1/dashboard/hr/").json()["data"]
    assert hr["metrics"]["total_employees"] == 6 and hr["metrics"]["late_arrivals"] == 1
    assert len(hr["attendance_trend"]) == 14 and hr["attendance_trend"][-1]["present"] == 1
    assert hr["recent_activity"][0]["target"] == "Ali Demo"
    manager = client_for(org["manager"]).get("/api/v1/dashboard/manager/").json()["data"]
    ali_row = next(m for m in manager["team"] if m["name"] == "Ali Demo")
    assert ali_row["today_status"] == "late" and ali_row["designation"] == "—"
    assert manager["team_attendance"]["present"] == 1
    spm = client_for(org["spm"]).get("/api/v1/dashboard/senior-pm/").json()["data"]
    assert spm["project_teams"][0]["team_size"] == 1
    assert spm["project_teams"][0]["present_today"] == 1
    assert set(spm["leave_summary"]) == {"pending", "approved_this_month", "on_leave_today"}
    lead = client_for(org["lead"]).get("/api/v1/dashboard/team-lead/").json()["data"]
    assert [m["name"] for m in lead["team"]] == ["Ali Demo"] and lead["review_tasks"] == []
    me = client_for(org["ali"]).get("/api/v1/dashboard/employee/").json()["data"]
    assert me["today"]["status"] == "late" and me["today"]["check_in_at"].endswith("+05:00")
    assert me["month_summary"] == {"present_days": 1, "late_days": 1, "leave_days": 0}
    assert len(me["leave_balances"]) == 3
    assert me["recent_activity"][0]["action"] == "created"
