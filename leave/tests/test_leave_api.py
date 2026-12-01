from datetime import date

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile

from attendance.tests.helpers import at, freeze
from audit.models import AuditEntry
from company_settings.models import Holiday
from employees.tests.helpers import client_for, make_employee
from leave.models import LeaveLedgerEntry
from notifications.models import Notification
from projects.models import Project
from teams.models import Team

pytestmark = pytest.mark.django_db
TODAY = date(2026, 11, 25)
BASE = "/api/v1/leave/"


@pytest.fixture(autouse=True)
def _frozen(monkeypatch, settings, tmp_path):
    settings.MEDIA_ROOT = str(tmp_path)
    freeze(monkeypatch, at(TODAY, 11, 0))


@pytest.fixture
def org():
    hr = make_employee(role="hr_admin", first_name="Sana", last_name="Demo")
    o = hr.organization
    manager = make_employee(o, role="manager", first_name="Imran", last_name="Demo")
    lead = make_employee(o, role="team_lead", managers=[manager], first_name="Zainab")
    apm = make_employee(o, role="associate_pm", first_name="Usman")
    spm = make_employee(o, role="senior_pm", first_name="Farah")
    ali = make_employee(o, managers=[manager], first_name="Ali", last_name="Demo")
    team = Team.objects.create(organization=o, name="Frontend", department=ali.user.department)
    team.team_lead = lead
    team.save()
    team.members.set([ali])
    project = Project.objects.create(
        organization=o, name="Portal", code="PPR", senior_pm=spm, associate_pm=apm
    )
    ali.projects.set([project])
    return {"hr": hr, "manager": manager, "lead": lead, "apm": apm, "spm": spm, "ali": ali}


def apply(client, **overrides):
    body = {
        "leave_type": "casual",
        "start_date": "2026-12-14",
        "end_date": "2026-12-15",
        "requested_days": 2,
        "reason": "Family wedding",
    }
    body.update(overrides)
    return client.post(f"{BASE}requests/", body, format="multipart")


def test_route_preview_and_submit_with_participants(org):
    ali = client_for(org["ali"])
    route = ali.get(f"{BASE}route/").json()["data"]
    assert route["routed_to"] == "managers" and route["problem"] is None
    kinds = [(p["name"], p["kind"]) for p in route["participants"]]
    assert ("Imran Demo", "decision_maker") in kinds and ("Sana Demo", "recipient") in kinds
    assert {k for _, k in kinds} == {"decision_maker", "reviewer", "recipient"}
    created = apply(ali, manager_ids=[str(org["manager"].pk)])
    assert created.status_code == 201, created.json()
    detail = created.json()["data"]
    assert detail["status"] == "pending" and detail["version"] == 0
    assert [s["id"] for s in detail["steps"]] == ["review", "decision"]
    assert detail["allowed_actions"] == ["cancel"]
    types = set(Notification.objects.values_list("recipient__first_name", "type"))
    assert ("Imran", "approval_required") in types and ("Sana", "leave_submitted") in types
    assert ("Zainab", "approval_required") in types


def test_submit_validation(org):
    ali = client_for(org["ali"])
    mid = str(org["manager"].pk)
    cases = [
        ({"end_date": "2026-12-13"}, "end_before_start"),
        ({"start_date": "2026-12-31", "end_date": "2027-01-01"}, "crosses_leave_year"),
        ({"start_date": "2026-12-12", "end_date": "2026-12-13"}, "no_working_days"),
        ({"requested_days": 3}, "duration_mismatch"),
        ({"reason": "no"}, "reason_required"),
        ({}, "manager_required"),
        ({"manager_ids": [str(org["hr"].pk)]}, "manager_invalid"),
        (
            {
                "start_date": "2026-12-01",
                "end_date": "2026-12-11",
                "requested_days": 9,
                "manager_ids": [mid],
            },
            "insufficient_balance",
        ),
    ]
    for overrides, code in cases:
        response = apply(ali, **overrides)
        assert response.status_code == 400 and response.json()["code"] == code, (overrides, code)
    bad_file = SimpleUploadedFile("note.pdf", b"not a pdf", content_type="application/pdf")
    assert apply(ali, manager_ids=[mid], attachment=bad_file).json()["code"] == (
        "attachment_invalid"
    )
    assert apply(ali, manager_ids=[mid]).status_code == 201
    assert apply(ali, manager_ids=[mid]).json()["code"] == "overlapping_leave"


def test_holidays_shorten_the_duration(org):
    Holiday.objects.create(organization=org["ali"].organization, date=date(2026, 12, 25), name="Q")
    response = apply(
        client_for(org["ali"]),
        start_date="2026-12-24",
        end_date="2026-12-28",
        requested_days=2,
        manager_ids=[str(org["manager"].pk)],
    )
    assert response.status_code == 201


def test_attachment_metadata(org):
    pdf = SimpleUploadedFile("invitation.pdf", b"%PDF-1.4 fake", content_type="application/pdf")
    detail = apply(
        client_for(org["ali"]), manager_ids=[str(org["manager"].pk)], attachment=pdf
    ).json()["data"]
    assert detail["attachment"] == {
        "name": "invitation.pdf",
        "size": 13,
        "content_type": "application/pdf",
    }


def test_approve_deducts_once_audits_and_notifies(org):
    request_id = apply(client_for(org["ali"]), manager_ids=[str(org["manager"].pk)]).json()["data"][
        "id"
    ]
    lead = client_for(org["lead"])
    recommended = lead.post(
        f"{BASE}requests/{request_id}/actions/",
        {"action": "recommend_approve", "comment": "Coverage arranged.", "version": 0},
        format="json",
    ).json()["data"]
    assert recommended["status"] == "under_review" and recommended["version"] == 1
    manager = client_for(org["manager"])
    url = f"{BASE}requests/{request_id}/actions/"
    stale = manager.post(url, {"action": "approve", "version": 0}, format="json")
    assert stale.status_code == 409 and stale.json()["code"] == "conflict"
    approved = manager.post(url, {"action": "approve", "version": 1}, format="json")
    assert approved.json()["data"]["status"] == "approved"
    again = manager.post(url, {"action": "approve", "version": 2}, format="json")
    assert again.json()["code"] == "already_decided"
    assert LeaveLedgerEntry.objects.filter(kind="deduction").count() == 1
    balances = client_for(org["ali"]).get(f"{BASE}balances/", {"year": 2026}).json()["data"]
    assert {"leave_type": "casual", "allocated": 7, "used": 2, "remaining": 5} in balances
    actions = set(AuditEntry.objects.values_list("entity", "action"))
    assert actions == {("leave_request", "approved"), ("leave_balance", "adjusted")}
    assert Notification.objects.filter(
        recipient=org["ali"].user, type="leave_approved", title="Your Casual leave was approved"
    ).exists()
    assert client_for(org["ali"]).post(url, {"action": "approve", "version": 2}).status_code == 409


def test_decline_needs_reason_and_self_approval_is_forbidden(org):
    request_id = apply(client_for(org["ali"]), manager_ids=[str(org["manager"].pk)]).json()["data"][
        "id"
    ]
    url = f"{BASE}requests/{request_id}/actions/"
    manager = client_for(org["manager"])
    assert (
        manager.post(url, {"action": "decline", "comment": "no", "version": 0}).json()["code"]
        == "comment_required"
    )
    assert client_for(org["ali"]).post(url, {"action": "approve", "version": 0}).status_code == 403
    outsider = make_employee(org["ali"].organization, role="manager")
    assert client_for(outsider).get(f"{BASE}requests/{request_id}/").status_code == 404
    declined = manager.post(
        url, {"action": "decline", "comment": "Release week", "version": 0}, format="json"
    ).json()["data"]
    assert declined["status"] == "declined" and declined["allowed_actions"] == []


def test_hr_override_and_insufficient_balance_at_approval(org):
    ali = client_for(org["ali"])
    mid = str(org["manager"].pk)
    first = apply(
        ali, start_date="2026-12-01", end_date="2026-12-04", requested_days=4, manager_ids=[mid]
    ).json()["data"]
    second = apply(
        ali, start_date="2026-12-07", end_date="2026-12-10", requested_days=4, manager_ids=[mid]
    ).json()["data"]
    hr = client_for(org["hr"])
    overridden = hr.post(
        f"{BASE}requests/{first['id']}/actions/",
        {"action": "override_approve", "comment": "Approved by HR", "version": 0},
        format="json",
    ).json()["data"]
    assert overridden["status"] == "approved"
    blocked = client_for(org["manager"]).post(
        f"{BASE}requests/{second['id']}/actions/", {"action": "approve", "version": 0}
    )
    assert blocked.status_code == 409 and blocked.json()["code"] == "insufficient_balance"


def test_cancel_pending_and_approved_with_reversal(org):
    ali = client_for(org["ali"])
    mid = str(org["manager"].pk)
    pending = apply(ali, manager_ids=[mid]).json()["data"]
    cancelled = ali.post(f"{BASE}requests/{pending['id']}/cancel/", {"version": 0}, format="json")
    assert cancelled.json()["data"]["status"] == "cancelled"
    approved = apply(ali, manager_ids=[mid]).json()["data"]
    client_for(org["manager"]).post(
        f"{BASE}requests/{approved['id']}/actions/", {"action": "approve", "version": 0}
    )
    assert (
        client_for(org["manager"])
        .post(f"{BASE}requests/{approved['id']}/cancel/", {"version": 1})
        .status_code
        == 403
    )
    assert (
        ali.post(f"{BASE}requests/{approved['id']}/cancel/", {"version": 0}).json()["code"]
        == "conflict"
    )
    done = ali.post(f"{BASE}requests/{approved['id']}/cancel/", {"version": 1}).json()["data"]
    assert done["status"] == "cancelled"
    assert list(
        LeaveLedgerEntry.objects.filter(request_id=approved["id"]).values_list("kind", flat=True)
    ) == ["deduction", "reversal"]
    assert (
        ali.post(f"{BASE}requests/{approved['id']}/cancel/", {"version": 2}).json()["code"]
        == "cannot_cancel"
    )


def test_routing_for_associate_pm_and_lonely_hr(org):
    apm = client_for(org["apm"])
    route = apm.get(f"{BASE}route/").json()["data"]
    assert route["routed_to"] == "senior_pm"
    assert apply(apm).status_code == 201
    solo_hr = make_employee(role="hr_admin")
    response = apply(client_for(solo_hr))
    assert response.status_code == 400 and response.json()["code"] == "no_approver"


def test_balances_ledger_and_allocations(org):
    ali = client_for(org["ali"])
    assert ali.get(f"{BASE}balances/", {"employee": str(org["manager"].pk)}).status_code == 403
    hr = client_for(org["hr"])
    body = {
        "employee_id": str(org["ali"].pk),
        "leave_type": "annual",
        "year": 2026,
        "days": 2,
        "reason": "Long service award",
    }
    entry = hr.post(f"{BASE}allocations/", body, format="json")
    assert entry.status_code == 201 and entry.json()["data"]["kind"] == "adjustment"
    assert hr.post(f"{BASE}allocations/", {**body, "days": 0}, format="json").json()["code"] == (
        "days_invalid"
    )
    assert (
        hr.post(f"{BASE}allocations/", {**body, "days": -10}, format="json").json()["code"]
        == "below_used"
    )
    ledger = hr.get(f"{BASE}ledger/", {"employee": str(org["ali"].pk), "year": 2026}).json()["data"]
    assert [e["kind"] for e in ledger] == ["allocation"] * 3 + ["adjustment"]
    assert (
        client_for(org["manager"]).post(f"{BASE}allocations/", body, format="json").status_code
        == 403
    )


def test_inbox_list_and_summary(org):
    request_id = apply(client_for(org["ali"]), manager_ids=[str(org["manager"].pk)]).json()["data"][
        "id"
    ]
    manager = client_for(org["manager"])
    pending = manager.get(f"{BASE}approvals/", {"tab": "pending"}).json()["data"]
    assert [(i["id"], i["stage"]) for i in pending] == [(request_id, "final_approval")]
    lead_inbox = client_for(org["lead"]).get(f"{BASE}approvals/", {"tab": "pending"}).json()
    assert lead_inbox["data"][0]["stage"] == "recommendation"
    manager.post(f"{BASE}requests/{request_id}/actions/", {"action": "approve", "version": 0})
    history = manager.get(f"{BASE}approvals/", {"tab": "history"}).json()["data"]
    assert history[0]["id"] == request_id and history[0]["status"] == "approved"
    rows = client_for(org["hr"]).get(f"{BASE}requests/", {"from": "2026-12-15"}).json()["data"]
    assert rows["count"] == 1
    assert client_for(org["ali"]).get(f"{BASE}requests/").status_code == 403
    mine = client_for(org["ali"]).get(f"{BASE}requests/me/").json()["data"]
    assert [r["id"] for r in mine] == [request_id]
    summary = client_for(org["hr"]).get(f"{BASE}summary/").json()["data"]
    assert summary == {"pending": 0, "approved_this_month": 0, "on_leave_today": 0}


def test_attendance_counts_people_on_leave(org, monkeypatch):
    request_id = apply(
        client_for(org["ali"]),
        start_date="2026-11-25",
        end_date="2026-11-25",
        requested_days=1,
        manager_ids=[str(org["manager"].pk)],
    ).json()["data"]["id"]
    client_for(org["manager"]).post(
        f"{BASE}requests/{request_id}/actions/", {"action": "approve", "version": 0}
    )
    summary = client_for(org["manager"]).get("/api/v1/attendance/summary/").json()["data"]
    assert summary["on_leave"] == 1
    assert client_for(org["hr"]).get(f"{BASE}summary/").json()["data"]["on_leave_today"] == 1
