from datetime import date

from django.db import transaction
from django.db.models import QuerySet

from attendance.domain.services import records as service
from attendance.domain.services.summary import today_summary
from attendance.models import AttendanceCorrection, AttendanceRecord
from attendance.queries import get_record, get_visible_record, org_records, record_for
from employees.domain.services.scope import visible_employee_ids
from employees.models import Employee
from employees.queries import get_employee
from shared import clock
from shared.tenancy import require_organization


def own_employee(actor) -> Employee:
    return get_employee(require_organization(actor), actor.pk)


class TodayUseCase:
    def execute(self, actor) -> tuple[date, AttendanceRecord | None]:
        employee = own_employee(actor)
        today = clock.local_today(employee.organization)
        return today, record_for(employee, today)


class CheckInUseCase:
    @transaction.atomic
    def execute(self, actor) -> AttendanceRecord:
        return service.check_in(own_employee(actor))


class CheckOutUseCase:
    @transaction.atomic
    def execute(self, actor) -> AttendanceRecord:
        return service.check_out(own_employee(actor))


class ListMineUseCase:
    def execute(self, actor, *, start: date | None, end: date | None):
        records = org_records(require_organization(actor)).filter(employee_id=actor.pk)
        if start:
            records = records.filter(date__gte=start)
        if end:
            records = records.filter(date__lte=end)
        return records.order_by("-date")


class ListRecordsUseCase:
    """Team or organization records (F5); Employees have no team view (403)."""

    def execute(self, actor) -> QuerySet[AttendanceRecord]:
        organization = require_organization(actor)
        if actor.role == "employee":
            raise PermissionError("You do not have permission to do this.")
        records = org_records(organization)
        ids = visible_employee_ids(actor)
        return records if ids is None else records.filter(employee_id__in=ids)


class GetRecordUseCase:
    def execute(self, actor, record_id) -> AttendanceRecord:
        require_organization(actor)
        return get_visible_record(actor, record_id)


class CorrectRecordUseCase:
    @transaction.atomic
    def execute(self, actor, record_id, data: dict) -> AttendanceRecord:
        record = get_record(require_organization(actor), record_id)
        updated = service.apply_correction(actor, record.employee, record.date, **data)
        return get_record(actor.organization, updated.pk)


class ListCorrectionsUseCase:
    def execute(self, actor, record_id) -> QuerySet[AttendanceCorrection]:
        record = get_visible_record(actor, record_id)
        return record.corrections.all()


class SummaryUseCase:
    def execute(self, actor) -> dict:
        require_organization(actor)
        return today_summary(actor)
