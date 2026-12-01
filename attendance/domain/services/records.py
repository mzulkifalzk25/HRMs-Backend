"""Check-in, check-out and corrections. The server takes the time (D-028)."""

from datetime import date, datetime

from django.db import IntegrityError, transaction

from attendance.domain import policy
from attendance.models import AttendanceCorrection, AttendanceRecord, RecordSource
from audit.domain.services.entries import record as audit
from audit.models import AuditAction, AuditEntity
from employees.models import Employee
from shared import clock
from shared.exceptions import ConflictError, DomainError

ALREADY_CHECKED_IN = "You have already checked in today."
NOT_CHECKED_IN = "Check in before checking out."
ALREADY_CHECKED_OUT = "You have already checked out today."


def compute(record: AttendanceRecord) -> AttendanceRecord:
    """Recomputes statuses and durations from the instants (stored for querying)."""
    zone = record.organization.zone
    record.check_in_status = (
        policy.classify_check_in(record.check_in_at, zone) if record.check_in_at else None
    )
    record.check_out_status = (
        policy.classify_check_out(record.check_out_at, zone) if record.check_out_at else None
    )
    record.duration_ms = policy.duration_ms(record.check_in_at, record.check_out_at)
    record.overtime_ms = policy.overtime_ms(record.check_out_at, zone)
    return record


def check_in(employee: Employee) -> AttendanceRecord:
    organization = employee.organization
    at = clock.now()
    day = policy.attendance_date(at, organization.zone)
    if AttendanceRecord.objects.filter(employee=employee, date=day).exists():
        raise ConflictError(ALREADY_CHECKED_IN, "already_checked_in")
    record = compute(
        AttendanceRecord(organization=organization, employee=employee, date=day, check_in_at=at)
    )
    try:
        with transaction.atomic():
            record.save()
    except IntegrityError as exc:  # a concurrent second check-in
        raise ConflictError(ALREADY_CHECKED_IN, "already_checked_in") from exc
    return record


def check_out(employee: Employee) -> AttendanceRecord:
    at = clock.now()
    day = policy.attendance_date(at, employee.organization.zone)
    record = (
        AttendanceRecord.objects.select_for_update()
        .filter(employee=employee, date=day)
        .select_related("organization")
        .first()
    )
    if record is None or record.check_in_at is None:
        raise DomainError(NOT_CHECKED_IN, "not_checked_in")
    if record.check_out_at is not None:
        raise ConflictError(ALREADY_CHECKED_OUT, "already_checked_out")
    record.check_out_at = at
    compute(record).save()
    return record


def validate_times(day: date, check_in_at, check_out_at, zone, *, same_day_message: str) -> None:
    if check_in_at is None and check_out_at is not None:
        raise DomainError("A check-out needs a check-in time.", "check_in_required")
    for value in (check_in_at, check_out_at):
        if value is not None and policy.attendance_date(value, zone) != day:
            raise DomainError(same_day_message, "time_not_on_day")
    if check_in_at and check_out_at and check_out_at <= check_in_at:
        raise DomainError("Check-out must be after check-in.", "check_out_before_check_in")


def apply_correction(
    actor,
    employee: Employee,
    day: date,
    *,
    check_in_at: datetime | None,
    check_out_at: datetime | None,
    reason: str,
) -> AttendanceRecord:
    """Sets a day's times (creating the record when missing), with a correction entry and an
    audit entry (F7, D-058). Same day, check-out after check-in, reason ≥ 5 characters."""
    organization = employee.organization
    zone = organization.zone
    reason = reason.strip()
    if len(reason) < policy.REASON_MIN_LENGTH:
        raise DomainError("Give a reason for this correction.", "reason_required")
    validate_times(
        day,
        check_in_at,
        check_out_at,
        zone,
        same_day_message="The time must be on the same day as the record.",
    )
    record = (
        AttendanceRecord.objects.select_for_update()
        .filter(employee=employee, date=day)
        .select_related("organization")
        .first()
    )
    before_in, before_out = (record.check_in_at, record.check_out_at) if record else (None, None)
    if record is None:
        record = AttendanceRecord(
            organization=organization,
            employee=employee,
            date=day,
            source=RecordSource.CORRECTION,
        )
    record.check_in_at, record.check_out_at, record.corrected = check_in_at, check_out_at, True
    compute(record).save()
    AttendanceCorrection.objects.create(
        organization=organization,
        record=record,
        actor=actor,
        actor_name=actor.full_name,
        reason=reason,
        before_check_in_at=before_in,
        before_check_out_at=before_out,
        after_check_in_at=check_in_at,
        after_check_out_at=check_out_at,
    )
    audit(
        actor,
        AuditAction.CORRECTED,
        AuditEntity.ATTENDANCE,
        record.pk,
        f"{employee.user.full_name}, {day.isoformat()}",
        before={
            "Check-in": policy.display_time(before_in, zone),
            "Check-out": policy.display_time(before_out, zone),
        },
        after={
            "Check-in": policy.display_time(check_in_at, zone),
            "Check-out": policy.display_time(check_out_at, zone),
        },
        reason=reason,
    )
    return record


def import_day(
    employee: Employee, day: date, check_in_at: datetime, check_out_at
) -> AttendanceRecord:
    """A past day from an Excel import (D-096): classified like a check-in, never overwrites."""
    if AttendanceRecord.objects.filter(employee=employee, date=day).exists():
        raise ConflictError("An attendance record already exists for this day.", "duplicate")
    record = AttendanceRecord(
        organization=employee.organization,
        employee=employee,
        date=day,
        check_in_at=check_in_at,
        check_out_at=check_out_at,
        source=RecordSource.IMPORT,
    )
    compute(record).save()
    return record
