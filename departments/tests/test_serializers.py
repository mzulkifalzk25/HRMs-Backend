import pytest

from departments.api.serializers.department_read import DepartmentReadSerializer
from departments.api.serializers.department_write import (
    DepartmentCreateWriteSerializer,
    DepartmentUpdateWriteSerializer,
)
from departments.queries import org_departments
from departments.tests.helpers import DepartmentFactory


@pytest.mark.django_db
def test_read_matches_the_contract():
    department = DepartmentFactory(name="Backend", code="BE")
    row = org_departments(department.organization).get()
    assert DepartmentReadSerializer(row).data == {
        "id": str(department.id),
        "name": "Backend",
        "code": "BE",
        "status": "active",
        "headcount": 0,
    }


@pytest.mark.parametrize(
    ("payload", "valid"),
    [
        ({"name": "Backend"}, True),
        ({"name": "Backend", "code": None}, True),
        ({"name": "Backend", "code": ""}, True),
        ({"name": "B"}, False),
        ({"name": "x" * 81}, False),
        ({"name": "Backend", "code": "BE 1"}, False),
        ({"name": "Backend", "code": "TOO-LONG-CODE"}, False),
    ],
)
def test_create_write(payload, valid):
    assert DepartmentCreateWriteSerializer(data=payload).is_valid() is valid


def test_update_write():
    assert not DepartmentUpdateWriteSerializer(data={}).is_valid()
    assert DepartmentUpdateWriteSerializer(data={"status": "inactive"}).is_valid()
    assert not DepartmentUpdateWriteSerializer(data={"status": "deleted"}).is_valid()
