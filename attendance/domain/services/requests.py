"""Attendance correction requests (provisional D-099, Q-ATT-04).

Anyone asks to correct their own day (today or earlier, also a day without a record). The
requester's active managers decide, otherwise active HR Administrators other than the requester.
HR may decide any request except their own. Approval applies the times like an HR correction.
"""

from attendance.domain import policy
from attendance.domain.services.records import apply_correction, validate_times
from attendance.models import AttendanceCorrectionRequest, CorrectionRequestStatus
from attendance.queries import record_for
from employees.models import Employee
from notifications.domain.rules import CORRECTIONS_LINK
from notifications.domain.services.notify import notify
from notifications.models import NotificationType
from shared import clock
from shared.exceptions import ConflictError, DomainError

ALREADY_DECIDED = "This request has already been decided."


def _active(employee: Employee) -> bool:
    user = employee.user
    return user.is_active and user.deactivated_at is None and not user.is_deleted


def decider_ids_for(requester: Employee) -> list[Employee]:
    managers = [m for m in requester.managers.all() if m.pk != requester.pk and _active(m)]
    if managers:
        return managers
    return [
        e
        for e in Employee.objects.for_org(requester.organization)
        .filter(user__role="hr_admin")
        .exclude(pk=requester.pk)
        .select_related("user")
        if _active(e)
    ]


def can_decide(viewer, request: AttendanceCorrectionRequest) -> bool:
    if request.status != CorrectionRequestStatus.PENDING:
        return False
    if str(viewer.pk) == str(request.employee_id):
        return False
    return viewer.role == "hr_admin" or any(
        str(d.pk) == str(viewer.pk) for d in request.deciders.all()
    )


def allowed_actions(viewer, request: AttendanceCorrectionRequest) -> list[str]:
    actions = ["approve", "decline"] if can_decide(viewer, request) else []
    if request.status == CorrectionRequestStatus.PENDING and str(viewer.pk) == str(
        request.employee_id
    ):
        actions.append("cancel")
    return actions


def submit(requester: Employee, *, date, check_in_at, check_out_at, reason: str):
    organization = requester.organization
    zone = organization.zone
    if date > clock.local_today(organization):
        raise DomainError("Pick today or an earlier day.", "date_in_future")
    reason = reason.strip()
    if len(reason) < policy.REASON_MIN_LENGTH:
        raise DomainError("Explain what happened (at least 5 characters).", "reason_required")
    validate_times(
        date,
        check_in_at,
        check_out_at,
        zone,
        same_day_message="The time must be on the chosen day.",
    )
    if AttendanceCorrectionRequest.objects.filter(
        employee=requester, date=date, status=CorrectionRequestStatus.PENDING
    ).exists():
        raise ConflictError("You already have a pending request for this day.", "duplicate_request")
    deciders = decider_ids_for(requester)
    if not deciders:
        raise ConflictError("Nobody can review this request yet. Contact HR.", "no_decider")
    current = record_for(requester, date)
    request = AttendanceCorrectionRequest.objects.create(
        organization=organization,
        employee=requester,
        date=date,
        current_check_in_at=current.check_in_at if current else None,
        current_check_out_at=current.check_out_at if current else None,
        requested_check_in_at=check_in_at,
        requested_check_out_at=check_out_at,
        reason=reason,
        submitted_at=clock.now(),
    )
    request.deciders.set(deciders)
    name = requester.user.full_name
    for decider in deciders:
        notify(
            decider.user,
            NotificationType.APPROVAL_REQUIRED,
            f"{name} asks for an attendance correction",
            body=f"For {date.isoformat()}: {reason}",
            link=CORRECTIONS_LINK,
            actor_name=name,
            source_type="correction_request",
            source_id=request.pk,
        )
    return request


def _lock(request: AttendanceCorrectionRequest) -> AttendanceCorrectionRequest:
    return AttendanceCorrectionRequest.objects.select_for_update().get(pk=request.pk)


def decide(viewer, request: AttendanceCorrectionRequest, *, approve: bool, note: str | None):
    locked = _lock(request)
    if locked.status != CorrectionRequestStatus.PENDING:
        raise ConflictError(ALREADY_DECIDED, "already_decided")
    if not can_decide(viewer, request):
        raise PermissionError("You do not have permission to do this.")
    note = (note or "").strip()
    if not approve and len(note) < policy.REASON_MIN_LENGTH:
        raise DomainError("Give a reason for declining (at least 5 characters).", "note_required")
    decider = Employee.objects.select_related("user").get(pk=viewer.pk)
    if approve:
        apply_correction(
            viewer,
            request.employee,
            request.date,
            check_in_at=request.requested_check_in_at,
            check_out_at=request.requested_check_out_at,
            reason=f"Correction request approved: {request.reason}",
        )
    request.status = (
        CorrectionRequestStatus.APPROVED if approve else CorrectionRequestStatus.DECLINED
    )
    request.decided_at = clock.now()
    request.decided_by = decider
    request.decision_note = note
    request.save(
        update_fields=["status", "decided_at", "decided_by", "decision_note", "updated_at"]
    )
    notify(
        request.employee.user,
        NotificationType.CORRECTION_DECIDED,
        f"Your attendance correction for {request.date.isoformat()} was {request.status}",
        body=note or None,
        link=CORRECTIONS_LINK,
        actor_name=viewer.full_name,
        source_type="correction_request",
        source_id=request.pk,
    )
    return request


def cancel(viewer, request: AttendanceCorrectionRequest):
    if str(viewer.pk) != str(request.employee_id):
        raise PermissionError("You do not have permission to do this.")
    locked = _lock(request)
    if locked.status != CorrectionRequestStatus.PENDING:
        raise ConflictError(ALREADY_DECIDED, "already_decided")
    request.status = CorrectionRequestStatus.CANCELLED
    request.decided_at = clock.now()
    request.decided_by = Employee.objects.get(pk=viewer.pk)
    request.save(update_fields=["status", "decided_at", "decided_by", "updated_at"])
    return request
