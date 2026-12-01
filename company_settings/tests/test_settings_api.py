import pytest

from audit.models import AuditEntry
from company_settings.queries import holiday_dates
from employees.tests.helpers import client_for, make_employee

pytestmark = pytest.mark.django_db
URL = "/api/v1/settings/"


@pytest.fixture
def hr():
    return make_employee(role="hr_admin", first_name="Sana", last_name="Demo")


def test_everyone_reads_defaults(hr):
    employee = make_employee(hr.organization)
    data = client_for(employee).get(URL).json()["data"]
    assert data["company"]["company_name"] == hr.organization.name
    assert data["company"]["timezone"] == "Asia/Karachi"
    assert data["default_allocation"] == {"medical_sick": 7, "casual": 7, "annual": 7}
    assert data["approvals"] == {"decision_rule": "any", "review_required": False}
    assert data["holidays"] == [] and data["updated_by_name"] is None
    assert client_for(employee).put(f"{URL}approvals/", {}).status_code == 403


def test_company_update_validates_and_audits_changed_fields(hr):
    client = client_for(hr)
    body = {
        "company_name": "Formbax",
        "legal_name": "",
        "contact_email": "hr@formbaxhr.test",
        "phone": "",
        "address": "",
    }
    data = client.put(f"{URL}company/", body, format="json").json()["data"]
    assert data["company"]["company_name"] == "Formbax" and data["updated_by_name"] == "Sana Demo"
    entry = AuditEntry.objects.get(entity="settings")
    assert entry.entity_label == "Company information"
    assert entry.after == {"Company name": "Formbax", "Contact email": "hr@formbaxhr.test"}
    bad = client.put(f"{URL}company/", {**body, "phone": "x"}, format="json")
    assert bad.status_code == 400
    client.put(f"{URL}company/", body, format="json")  # no change, no entry
    assert AuditEntry.objects.count() == 1


def test_allocation_and_approvals(hr):
    client = client_for(hr)
    data = client.put(
        f"{URL}leave-allocation/", {"medical_sick": 7, "casual": 8, "annual": 7}, format="json"
    ).json()["data"]
    assert data["default_allocation"]["casual"] == 8
    assert AuditEntry.objects.get().after == {"Casual": "8"}
    assert (
        client.put(
            f"{URL}leave-allocation/", {"medical_sick": -1, "casual": 8, "annual": 7}, format="json"
        ).status_code
        == 400
    )
    approvals = client.put(
        f"{URL}approvals/", {"decision_rule": "all", "review_required": True}, format="json"
    ).json()["data"]["approvals"]
    assert approvals == {"decision_rule": "all", "review_required": True}


def test_holidays_add_remove_unique_and_scoped(hr):
    client = client_for(hr)
    created = client.post(
        f"{URL}holidays/", {"date": "2026-12-25", "name": "Quaid Day"}, format="json"
    )
    assert created.status_code == 201
    holiday = created.json()["data"]["holidays"][0]
    assert holiday["date"] == "2026-12-25"
    again = client.post(f"{URL}holidays/", {"date": "2026-12-25", "name": "Again"}, format="json")
    assert again.json()["code"] == "holiday_date_taken"
    assert len(holiday_dates(hr.organization)) == 1
    other = make_employee(role="hr_admin")
    assert client_for(other).delete(f"{URL}holidays/{holiday['id']}/").status_code == 404
    assert client.delete(f"{URL}holidays/{holiday['id']}/").json()["data"]["holidays"] == []
    assert list(AuditEntry.objects.values_list("before", flat=True).order_by("at")) == [
        None,
        {"2026-12-25": "Quaid Day"},
    ]
