"""Read-only attendance access, scoped to one organization (role scope: employees module)."""

from datetime import date

from django.db.models import QuerySet

from attendance.models import AttendanceRecord
from employees.domain.services.scope import can_see
from employees.models import Employee
from shared.exceptions import NotFoundError

NOT_FOUND = "The requested attendance record was not found."


def org_records(organization) -> QuerySet[AttendanceRecord]:
    return AttendanceRecord.objects.for_org(organization).select_related(
        "employee__user", "employee__user__department"
    )


def record_for(employee: Employee, day: date) -> AttendanceRecord | None:
    return org_records(employee.organization).filter(employee=employee, date=day).first()


def get_record(organization, record_id) -> AttendanceRecord:
    record = org_records(organization).filter(pk=record_id).first()
    if record is None:
        raise NotFoundError(NOT_FOUND, "attendance_not_found")
    return record


def get_visible_record(viewer, record_id) -> AttendanceRecord:
    record = get_record(viewer.organization, record_id)
    if not can_see(viewer, record.employee_id):
        raise NotFoundError(NOT_FOUND, "attendance_not_found")
    return record


def active_people(organization) -> QuerySet[Employee]:
    """People who can work today: signed-up accounts, not deactivated."""
    return Employee.objects.for_org(organization).filter(
        user__is_active=True, user__deactivated_at__isnull=True, user__is_deleted=False
    )
