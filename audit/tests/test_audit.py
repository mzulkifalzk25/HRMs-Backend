import pytest
from django.db import connection, transaction
from django.db.utils import DatabaseError
from rest_framework.test import APIClient

from accounts.tests.helpers import UserFactory
from audit.domain.services.entries import record
from audit.models import AppendOnlyError, AuditEntry

pytestmark = pytest.mark.django_db
URL = "/api/v1/audit/"


def client_for(user) -> APIClient:
    client = APIClient()
    client.force_authenticate(user)
    return client


def test_record_stores_display_fields_and_actor_name():
    hr = UserFactory(role="hr_admin", first_name="Sana", last_name="Demo")
    entry = record(
        hr,
        "updated",
        "employee",
        hr.pk,
        "Sana Demo",
        before={"Phone": "—"},
        after={"Phone": "+92 300 1111111"},
        reason="  ",
    )
    assert entry.organization == hr.organization
    assert entry.actor_name == "Sana Demo" and entry.reason is None
    assert entry.after == {"Phone": "+92 300 1111111"}


def test_entries_cannot_be_changed_or_deleted():
    hr = UserFactory(role="hr_admin")
    entry = record(hr, "created", "employee", hr.pk, "x")
    with pytest.raises(AppendOnlyError):
        entry.save()
    with pytest.raises(AppendOnlyError):
        entry.delete()
    with pytest.raises(DatabaseError), transaction.atomic(), connection.cursor() as cursor:
        cursor.execute("UPDATE audit_auditentry SET actor_name = 'x'")
    with pytest.raises(DatabaseError), transaction.atomic():
        AuditEntry.objects.all().delete()


def test_list_is_hr_only_and_scoped_to_the_organization():
    hr = UserFactory(role="hr_admin")
    other = UserFactory(role="hr_admin")  # another organization
    record(hr, "created", "employee", hr.pk, "mine")
    record(other, "created", "employee", other.pk, "theirs")
    body = client_for(hr).get(URL).json()["data"]
    assert [r["entity_label"] for r in body["results"]] == ["mine"]
    employee = UserFactory(organization=hr.organization)
    assert client_for(employee).get(URL).status_code == 403


def test_filters_ordering_and_actors():
    hr = UserFactory(role="hr_admin", first_name="Zed", last_name="A")
    hr2 = UserFactory(
        role="hr_admin", organization=hr.organization, first_name="Amy", last_name="B"
    )
    record(hr, "created", "employee", hr.pk, "first")
    record(hr2, "corrected", "attendance", hr.pk, "second")
    client = client_for(hr)
    assert client.get(URL, {"action": "corrected"}).json()["data"]["count"] == 1
    assert client.get(URL, {"actor": str(hr.pk)}).json()["data"]["count"] == 1
    oldest = client.get(URL, {"ordering": "at"}).json()["data"]["results"]
    assert [r["entity_label"] for r in oldest] == ["first", "second"]
    assert client.get(URL, {"from": "2000-01-01", "to": "2000-01-02"}).json()["data"]["count"] == 0
    assert client.get(URL, {"action": "nope"}).status_code == 400
    actors = client.get(f"{URL}actors/").json()["data"]
    assert [a["name"] for a in actors] == ["Amy B", "Zed A"]
