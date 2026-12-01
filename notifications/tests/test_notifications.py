import datetime

import pytest

from employees.tests.helpers import client_for, make_employee
from notifications.domain.services.notify import notify
from notifications.models import Notification
from teams.models import Team

pytestmark = pytest.mark.django_db


def test_notify_respects_mutes_and_dedupe():
    person = make_employee()
    client = client_for(person)
    put = client.put(
        "/api/v1/notifications/preferences/", {"muted": ["announcement"]}, format="json"
    )
    assert put.json()["data"] == {"muted": ["announcement"]}
    assert notify(person.user, "announcement", "Muted") is None
    assert notify(person.user, "attendance_reminder", "Once", dedupe_key="k") is not None
    assert notify(person.user, "attendance_reminder", "Twice", dedupe_key="k") is None
    bad = client.put(
        "/api/v1/notifications/preferences/", {"muted": ["leave_approved"]}, format="json"
    )
    assert bad.json()["code"] == "type_not_mutable"


def test_list_count_read_and_ownership():
    person = make_employee()
    other = make_employee(person.organization)
    first = notify(person.user, "leave_approved", "Approved", link="/leave/requests/x")
    notify(person.user, "leave_declined", "Declined")
    theirs = notify(other.user, "leave_declined", "Not yours")
    client = client_for(person)
    page = client.get("/api/v1/notifications/", {"page_size": 8}).json()["data"]
    assert page["count"] == 2
    item = next(n for n in page["results"] if n["id"] == str(first.pk))
    assert item["link"] == "/leave/requests/x" and item["body"] is None and item["read"] is False
    assert client.get("/api/v1/notifications/unread-count/").json()["data"] == {"count": 2}
    assert client.post(f"/api/v1/notifications/{first.pk}/read/").json()["data"]["read"] is True
    assert client.post(f"/api/v1/notifications/{theirs.pk}/read/").status_code == 404
    filtered = client.get("/api/v1/notifications/", {"status": "unread"}).json()["data"]
    assert filtered["count"] == 1
    today = datetime.date.today().isoformat()
    assert (
        client.get("/api/v1/notifications/", {"from": "2000-01-01", "to": today}).json()["data"][
            "count"
        ]
        == 2
    )
    assert client.post("/api/v1/notifications/read-all/").json()["data"] == {"updated": 1}


def test_announcements_audience_notifications_and_visibility():
    hr = make_employee(role="hr_admin", first_name="Sana", last_name="Demo")
    org = hr.organization
    engineering = hr.user.department
    engineer = make_employee(org, department=engineering)
    outsider = make_employee(org)
    team = Team.objects.create(organization=org, name="Frontend", department=engineering)
    team.members.set([outsider])
    client = client_for(hr)
    body = {
        "title": "Engineering town hall",
        "body": "Join the town hall at 4:00 PM.",
        "audience": {"kind": "departments", "ids": [str(engineering.pk)]},
        "expires_on": None,
    }
    created = client.post("/api/v1/announcements/", body, format="json")
    assert created.status_code == 201
    data = created.json()["data"]
    assert data["audience_label"] == f"Departments: {engineering.name}"
    assert data["author_name"] == "Sana Demo"
    assert Notification.objects.filter(type="announcement").count() == 1  # engineer, not author
    assert Notification.objects.get(type="announcement").recipient == engineer.user
    assert len(client_for(engineer).get("/api/v1/announcements/").json()["data"]) == 1
    assert client_for(outsider).get("/api/v1/announcements/").json()["data"] == []
    teams = {**body, "audience": {"kind": "teams", "ids": [str(team.pk)]}}
    client.post("/api/v1/announcements/", teams, format="json")
    assert len(client_for(outsider).get("/api/v1/announcements/").json()["data"]) == 1
    empty = client.post(
        "/api/v1/announcements/", {**body, "audience": {"kind": "teams", "ids": []}}, format="json"
    )
    assert empty.json()["code"] == "audience_invalid"
    past = client.post(
        "/api/v1/announcements/", {**body, "expires_on": "2000-01-01"}, format="json"
    )
    assert past.json()["code"] == "expiry_in_past"
    archived = client.post(f"/api/v1/announcements/{data['id']}/archive/").json()["data"]
    assert archived["archived"] is True
    assert client_for(engineer).get("/api/v1/announcements/").json()["data"] == []
    assert len(client.get("/api/v1/announcements/").json()["data"]) == 1
    everything = client.get("/api/v1/announcements/", {"include_inactive": "true"})
    assert len(everything.json()["data"]) == 2
    assert (
        client_for(engineer).get("/api/v1/announcements/", {"include_inactive": "true"}).status_code
        == 403
    )
    assert (
        client_for(engineer).post("/api/v1/announcements/", body, format="json").status_code == 403
    )
