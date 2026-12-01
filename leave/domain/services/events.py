"""Side effects of leave events: notifications (H.2) and audit entries (contract L)."""

from audit.domain.services.entries import record as audit
from audit.models import AuditEntity
from company_settings.domain.rules import LEAVE_TYPE_LABELS
from employees.models import Employee
from leave.domain.policy import days_label
from leave.domain.recipients import leave_event_recipients, leave_message
from leave.domain.workflow import Step
from leave.models import LeaveRequest
from notifications.domain.rules import leave_link
from notifications.domain.services.notify import notify


def _date(day) -> str:
    return f"{day.day} {day.strftime('%b %Y')}"


def period(request: LeaveRequest) -> str:
    span = (
        _date(request.start_date)
        if request.start_date == request.end_date
        else f"{_date(request.start_date)} – {_date(request.end_date)}"
    )
    return f"{span} ({days_label(request.requested_days)})"


def request_label(request: LeaveRequest) -> str:
    return (
        f"{request.employee.user.full_name}, {LEAVE_TYPE_LABELS[request.leave_type]} "
        f"{request.start_date.isoformat()} to {request.end_date.isoformat()}"
    )


def _hr_ids(organization) -> list[str]:
    return [
        str(i)
        for i in Employee.objects.for_org(organization)
        .filter(
            user__role="hr_admin",
            user__is_active=True,
            user__deactivated_at__isnull=True,
            user__is_deleted=False,
        )
        .values_list("pk", flat=True)
    ]


def notify_event(
    event: str,
    request: LeaveRequest,
    actor,
    *,
    comment: str | None = None,
    was_pending: bool = False,
) -> None:
    steps = [Step.from_dict(s) for s in request.steps]
    recipients = leave_event_recipients(
        event,
        requester_id=str(request.employee_id),
        decider_ids=[i for s in steps if s.kind == "decision" for i in s.assignee_ids],
        reviewer_ids=[i for s in steps if s.kind == "review" for i in s.assignee_ids],
        hr_ids=_hr_ids(request.organization),
        actor_id=str(actor.pk),
        was_pending=was_pending,
    )
    users = {
        str(e.pk): e.user
        for e in Employee.objects.filter(pk__in=[r.employee_id for r in recipients]).select_related(
            "user"
        )
    }
    for recipient in recipients:
        user = users.get(recipient.employee_id)
        if user is None:
            continue
        title, body = leave_message(
            recipient,
            employee_name=request.employee.user.full_name,
            leave_type_label=LEAVE_TYPE_LABELS[request.leave_type],
            period=period(request),
            for_requester=recipient.employee_id == str(request.employee_id),
            comment=comment,
        )
        notify(
            user,
            recipient.type,
            title,
            body=body,
            link=leave_link(request.pk),
            actor_name=actor.full_name,
            source_type="leave_request",
            source_id=request.pk,
        )


def audit_status(request: LeaveRequest, actor, action: str, before: str, after: str, reason):
    audit(
        actor,
        action,
        AuditEntity.LEAVE_REQUEST,
        request.pk,
        request_label(request),
        before={"Status": before},
        after={"Status": after},
        reason=reason,
    )
