from datetime import date, timedelta

import pytest

from attendance.domain.services.reminders import send_reminders
from attendance.tests.helpers import at, freeze
from employees.tests.helpers import client_for, make_employee
from notifications.models import Notification

pytestmark = pytest.mark.django_db
DAY = date(2026, 11, 25)  # a Wednesday
BASE = "/api/v1/attendance/"


@pytest.fixture
def org():
    hr = make_employee(role="hr_admin")
    manager = make_employee(hr.organization, role="manager")
    ali = make_employee(hr.organization, managers=[manager])
    return {"hr": hr, "manager": manager, "ali": ali, "org": hr.organization}


def test_reminders_once_per_day_and_missing_check_out(org, monkeypatch):
    freeze(monkeypatch, at(DAY - timedelta(days=1), 9, 0))
    client_for(org["ali"]).post(f"{BASE}me/check-in/")  # never checks out
    freeze(monkeypatch, at(DAY, 9, 14))
    send_reminders(org["org"])
    assert Notification.objects.filter(title="You have not checked in today").count() == 0
    assert Notification.objects.filter(title__startswith="You did not check out").count() == 1
    freeze(monkeypatch, at(DAY, 9, 16))
    assert send_reminders(org["org"]) == 3
    assert send_reminders(org["org"]) == 0
    ali_titles = set(
        Notification.objects.filter(recipient=org["ali"].user).values_list("title", flat=True)
    )
    assert ali_titles == {"You have not checked in today", "You did not check out on 24 Nov 2026"}
    saturday = date(2026, 11, 28)
    freeze(monkeypatch, at(saturday, 10, 0))
    send_reminders(org["org"])
    assert not Notification.objects.filter(dedupe_key=f"check-in:{saturday.isoformat()}").exists()
