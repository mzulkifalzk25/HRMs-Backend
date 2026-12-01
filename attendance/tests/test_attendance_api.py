from datetime import date, timedelta

import pytest

from attendance.models import AttendanceRecord
from attendance.tests.helpers import at, freeze
from audit.models import AuditEntry
from employees.tests.helpers import client_for, make_employee
from notifications.models import Notification

pytestmark = pytest.mark.django_db
DAY = date(2026, 11, 25)  # a Wednesday
BASE = "/api/v1/attendance/"


@pytest.fixture
def org():
    hr = make_employee(role="hr_admin", first_name="Sana", last_name="Demo")
    manager = make_employee(hr.organization, role="manager", first_name="Imran", last_name="Demo")
    ali = make_employee(hr.organization, managers=[manager], first_name="Ali", last_name="Demo")
    return {"hr": hr, "manager": manager, "ali": ali, "org": hr.organization}


def test_check_in_out_flow(org, monkeypatch):
    client = client_for(org["ali"])
    freeze(monkeypatch, at(DAY, 9, 20))
    assert client.get(f"{BASE}me/today/").json()["data"] == {"date": "2026-11-25", "record": None}
    assert client.post(f"{BASE}me/check-out/").json()["code"] == "not_checked_in"
    created = client.post(f"{BASE}me/check-in/")
    assert created.status_code == 201
    record = created.json()["data"]
    assert record["check_in_status"] == "late" and record["overtime_ms"] is None
    assert record["check_in_at"].startswith("2026-11-25T09:20:00") and record[
        "check_in_at"
    ].endswith("+05:00")
    assert client.post(f"{BASE}me/check-in/").status_code == 409
    freeze(monkeypatch, at(DAY, 18, 2, 41))
    out = client.post(f"{BASE}me/check-out/").json()["data"]
    assert out["duration_ms"] == 31361000 and out["overtime_ms"] == 161000
    assert out["check_out_status"] == "within_window"
    assert client.post(f"{BASE}me/check-out/").json()["code"] == "already_checked_out"
    mine = client.get(f"{BASE}me/", {"from": "2026-11-01", "to": "2026-11-30"}).json()["data"]
    assert [r["id"] for r in mine] == [record["id"]]


def test_team_list_scope_filters_and_detail(org, monkeypatch):
    freeze(monkeypatch, at(DAY, 9, 0))
    client_for(org["ali"]).post(f"{BASE}me/check-in/")
    outsider = make_employee(org["org"])
    freeze(monkeypatch, at(DAY - timedelta(days=1), 9, 30))
    client_for(outsider).post(f"{BASE}me/check-in/")  # left open: incomplete today
    freeze(monkeypatch, at(DAY, 10, 0))
    manager = client_for(org["manager"])
    rows = manager.get(BASE).json()["data"]["results"]
    assert [r["employee_name"] for r in rows] == ["Ali Demo"]
    hr = client_for(org["hr"])
    assert hr.get(BASE, {"filter": "incomplete"}).json()["data"]["count"] == 1
    assert hr.get(BASE, {"filter": "late"}).json()["data"]["count"] == 1
    assert hr.get(BASE, {"from": "2026-11-25", "to": "2026-11-25"}).json()["data"]["count"] == 1
    assert hr.get(BASE, {"page_size": 5000}).status_code == 200
    assert client_for(org["ali"]).get(BASE).status_code == 403
    outsider_record = AttendanceRecord.objects.get(employee=outsider)
    assert manager.get(f"{BASE}{outsider_record.pk}/").status_code == 404
    assert hr.get(f"{BASE}{outsider_record.pk}/").status_code == 200


def test_hr_correction_with_history_and_audit(org, monkeypatch):
    freeze(monkeypatch, at(DAY, 9, 20))
    record_id = client_for(org["ali"]).post(f"{BASE}me/check-in/").json()["data"]["id"]
    freeze(monkeypatch, at(DAY, 12, 10))
    hr = client_for(org["hr"])
    url = f"{BASE}{record_id}/corrections/"
    body = {
        "check_in_at": "2026-11-25T09:00:00.000+05:00",
        "check_out_at": "2026-11-25T18:05:00.000+05:00",
        "reason": "Biometric device was offline",
    }
    assert hr.post(url, {**body, "reason": "no"}, format="json").json()["code"] == (
        "reason_required"
    )
    wrong_day = {**body, "check_out_at": "2026-11-26T18:05:00.000+05:00"}
    assert hr.post(url, wrong_day, format="json").json()["code"] == "time_not_on_day"
    backwards = {**body, "check_out_at": "2026-11-25T08:00:00.000+05:00"}
    assert hr.post(url, backwards, format="json").json()["code"] == "check_out_before_check_in"
    assert client_for(org["manager"]).post(url, body, format="json").status_code == 403
    corrected = hr.post(url, body, format="json").json()["data"]
    assert corrected["corrected"] is True and corrected["check_in_status"] == "on_time"
    history = client_for(org["ali"]).get(url).json()["data"]
    assert history[0]["actor_name"] == "Sana Demo"
    assert history[0]["before"]["check_out_at"] is None
    entry = AuditEntry.objects.get(action="corrected")
    assert entry.before == {"Check-in": "9:20:00 AM", "Check-out": "none"}
    assert entry.after == {"Check-in": "9:00:00 AM", "Check-out": "6:05:00 PM"}
    assert entry.entity_label == "Ali Demo, 2026-11-25"


def test_correction_request_lifecycle(org, monkeypatch):
    freeze(monkeypatch, at(DAY, 10, 0))
    ali = client_for(org["ali"])
    body = {
        "date": "2026-11-24",
        "check_in_at": "2026-11-24T08:55:00.000+05:00",
        "check_out_at": "2026-11-24T18:05:00.000+05:00",
        "reason": "Forgot to check out after the client call.",
    }
    future = ali.post(f"{BASE}correction-requests/", {**body, "date": "2026-11-26"}, format="json")
    assert future.json()["code"] == "date_in_future"
    created = ali.post(f"{BASE}correction-requests/", body, format="json")
    assert created.status_code == 201
    item = created.json()["data"]
    assert item["decider_names"] == ["Imran Demo"] and item["allowed_actions"] == ["cancel"]
    assert item["current"] == {"check_in_at": None, "check_out_at": None}
    duplicate = ali.post(f"{BASE}correction-requests/", body, format="json")
    assert duplicate.json()["code"] == "duplicate_request"
    assert Notification.objects.get(type="approval_required").recipient == org["manager"].user
    manager = client_for(org["manager"])
    review = manager.get(f"{BASE}correction-requests/", {"scope": "to_review"}).json()["data"]
    assert review["results"][0]["allowed_actions"] == ["approve", "decline"]
    url = f"{BASE}correction-requests/{item['id']}/"
    assert ali.post(f"{url}approve/", {}, format="json").status_code == 403
    assert manager.post(f"{url}decline/", {"note": "no"}, format="json").json()["code"] == (
        "note_required"
    )
    approved = manager.post(f"{url}approve/", {"note": None}, format="json").json()["data"]
    assert approved["status"] == "approved" and approved["decided_by_name"] == "Imran Demo"
    record = AttendanceRecord.objects.get(employee=org["ali"], date=date(2026, 11, 24))
    assert record.corrected and record.check_in_status == "early"
    assert AuditEntry.objects.get(action="corrected").reason.startswith(
        "Correction request approved:"
    )
    assert Notification.objects.get(type="correction_decided").recipient == org["ali"].user
    assert manager.post(f"{url}decline/", {"note": "Too late now"}).json()["code"] == (
        "already_decided"
    )
    outsider = make_employee(org["org"])
    assert client_for(outsider).post(f"{url}cancel/").status_code == 404


def test_hr_decides_when_no_manager_and_cancel(org, monkeypatch):
    freeze(monkeypatch, at(DAY, 10, 0))
    loner = make_employee(org["org"])
    body = {
        "date": "2026-11-25",
        "check_in_at": "2026-11-25T09:00:00.000+05:00",
        "reason": "Card reader broken",
    }
    item = client_for(loner).post(f"{BASE}correction-requests/", body, format="json").json()["data"]
    assert item["decider_names"] == ["Sana Demo"]
    hr_view = client_for(org["hr"]).get(f"{BASE}correction-requests/", {"scope": "to_review"})
    assert hr_view.json()["data"]["count"] == 1
    cancelled = client_for(loner).post(f"{BASE}correction-requests/{item['id']}/cancel/")
    assert cancelled.json()["data"]["status"] == "cancelled"
    lonely_hr_org = make_employee(role="hr_admin")
    blocked = client_for(lonely_hr_org).post(f"{BASE}correction-requests/", body, format="json")
    assert blocked.json()["code"] == "no_decider"


def test_summary_counts(org, monkeypatch):
    freeze(monkeypatch, at(DAY, 9, 30))
    client_for(org["ali"]).post(f"{BASE}me/check-in/")
    summary = client_for(org["hr"]).get(f"{BASE}summary/").json()["data"]
    assert summary == {
        "date": "2026-11-25",
        "total": 3,
        "present": 1,
        "late": 1,
        "on_leave": 0,
        "not_checked_in": 2,
        "absent": 0,
        "incomplete": 0,
    }
    own = client_for(org["ali"]).get(f"{BASE}summary/").json()["data"]
    assert own["total"] == 1 and own["present"] == 1
    team = client_for(org["manager"]).get(f"{BASE}summary/").json()["data"]
    assert team["total"] == 1
