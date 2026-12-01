"""Leave requests: submit, act (decide, recommend, comment, HR override), cancel.

Rules (D-060 to D-068, D-088, D-089; provisional D-090): working days Mon-Fri minus holidays,
whole days; no overlap with own pending/approved leave; backdating allowed; no negative balance
(checked at submission and again at approval, pending requests do not reserve days); one leave
year per request; requester cancels pending, or approved leave until the day before it starts.
"""

from company_settings.domain.rules import LEAVE_TYPE_LABELS
from company_settings.models import DecisionRule
from company_settings.queries import get_settings, holiday_dates
from employees.models import Employee
from leave.domain import policy
from leave.domain.duration import leave_days, ranges_overlap
from leave.domain.routing import LeaveRoute, route_leave_request
from leave.domain.services.events import audit_status, notify_event
from leave.domain.services.ledger import add_entry, ensure_allocated, lock_employee
from leave.domain.workflow import (
    OPEN_STATUSES,
    REASON_REQUIRED,
    Action,
    Step,
    allowed_actions,
    derive_status,
    evaluate,
    step_id_for,
)
from leave.models import (
    ApprovalAction,
    LeaveLedgerEntry,
    LeaveParticipant,
    LeaveRequest,
    LedgerKind,
    ParticipantKind,
)
from leave.queries import org_context
from leave.queries.balances import balance_of
from shared import clock
from shared.exceptions import ConflictError, DomainError

CONFLICT = "This request changed while you were looking at it. The latest version is now shown."
ALREADY_DECIDED = "This request has already been decided."


def _invalid(message: str, code: str = "validation_error"):
    return DomainError(message, code)


# --- workflow helpers ---------------------------------------------------------------------


def steps_of(request: LeaveRequest) -> list[Step]:
    return [Step.from_dict(s) for s in request.steps]


def actions_of(request: LeaveRequest) -> list[Action]:
    return [
        Action(str(a.actor_id), a.kind, a.step_id)
        for a in ApprovalAction.objects.filter(request=request).order_by("at", "created_at")
    ]


def allowed_for(request: LeaveRequest, viewer, actions: list[Action] | None = None) -> list[str]:
    return allowed_actions(
        steps=steps_of(request),
        actions=actions if actions is not None else actions_of(request),
        requester_id=str(request.employee_id),
        start_date=request.start_date,
        today=clock.local_today(request.organization),
        viewer_id=str(viewer.pk),
        viewer_role=viewer.role,
    )


def build_steps(organization, route: LeaveRoute) -> list[dict]:
    settings = get_settings(organization)
    steps: list[dict] = []
    if route.reviewer_ids:
        steps.append(
            Step(
                "review",
                "review",
                "parallel",
                "all",
                settings.review_required,
                tuple(route.reviewer_ids),
            ).to_dict()
        )
    rule = settings.decision_rule
    steps.append(
        Step(
            "decision",
            "decision",
            "sequential" if rule == DecisionRule.SEQUENTIAL else "parallel",
            "any" if rule == DecisionRule.ANY else "all",
            True,
            tuple(route.decider_ids),
        ).to_dict()
    )
    return steps


def participants_of(route: LeaveRoute) -> list[tuple[str, str, bool]]:
    return (
        [(i, ParticipantKind.DECISION_MAKER, False) for i in route.decider_ids]
        + [(i, ParticipantKind.REVIEWER, False) for i in route.reviewer_ids]
        + [(i, ParticipantKind.RECIPIENT, True) for i in route.mandatory_recipient_ids]
    )


def route_for(requester: Employee, selected_manager_ids=None) -> LeaveRoute:
    selected = [str(i) for i in selected_manager_ids] if selected_manager_ids else None
    return route_leave_request(str(requester.pk), org_context(requester.organization), selected)


# --- submit -------------------------------------------------------------------------------


def _check_attachment(attachment) -> tuple[str, int, str] | None:
    if attachment is None:
        return None
    name = attachment.name or "attachment"
    head = attachment.read(16)
    attachment.seek(0)
    content_type = policy.sniff_content_type(head)
    if not name.lower().endswith(policy.ATTACHMENT_EXTENSIONS) or content_type is None:
        raise _invalid("Attach a PDF, JPG or PNG file.", "attachment_invalid")
    if attachment.size > policy.ATTACHMENT_MAX_BYTES:
        raise _invalid("The file is larger than 5 MB.", "attachment_too_large")
    return name, attachment.size, content_type


def _open_or_approved(employee: Employee):
    return LeaveRequest.objects.filter(employee=employee, status__in=[*OPEN_STATUSES, "approved"])


def submit(
    requester: Employee,
    *,
    leave_type: str,
    start_date,
    end_date,
    requested_days: int,
    reason: str,
    manager_ids=None,
    attachment=None,
) -> LeaveRequest:
    organization = requester.organization
    if end_date < start_date:
        raise _invalid("The end date must be on or after the start date.", "end_before_start")
    if policy.leave_year_of(start_date) != policy.leave_year_of(end_date):
        raise _invalid(
            "A request must stay within one leave year. Split it into two requests.",
            "crosses_leave_year",
        )
    days = leave_days(start_date, end_date, holiday_dates(organization, start_date, end_date))
    if days == 0:
        raise _invalid(
            "These dates contain no working days (Monday to Friday, not a holiday).",
            "no_working_days",
        )
    if requested_days != days:
        raise _invalid(
            f"The duration does not match the dates ({days} working days).", "duration_mismatch"
        )
    reason = reason.strip()
    if len(reason) < policy.REASON_MIN_LENGTH:
        raise _invalid(
            f"Give a reason (at least {policy.REASON_MIN_LENGTH} characters).", "reason_required"
        )
    file_info = _check_attachment(attachment)
    lock_employee(requester)
    if not policy.ALLOW_OVERLAP:
        clash = next(
            (
                r
                for r in _open_or_approved(requester)
                if ranges_overlap(r.start_date, r.end_date, start_date, end_date)
            ),
            None,
        )
        if clash:
            raise _invalid(
                f"You already have leave from {clash.start_date.isoformat()} to "
                f"{clash.end_date.isoformat()}.",
                "overlapping_leave",
            )
    year = policy.leave_year_of(start_date)
    ensure_allocated(requester, year)
    remaining = balance_of(requester, year, leave_type)["remaining"]
    if days > remaining and not policy.ALLOW_NEGATIVE_BALANCE:
        noun = "day remains" if remaining == 1 else "days remain"
        raise _invalid(
            f"Only {remaining} {LEAVE_TYPE_LABELS[leave_type]} {noun}.", "insufficient_balance"
        )
    route = route_for(requester, manager_ids)
    if route.target == "managers":
        choices = {c["id"] for c in route.manager_choices}
        if not manager_ids:
            raise _invalid("Choose at least one manager.", "manager_required")
        if any(str(i) not in choices for i in manager_ids):
            raise _invalid("Choose from your own managers.", "manager_invalid")
    if route.problem:
        raise DomainError(route.problem, "no_approver")
    now = clock.now()
    request = LeaveRequest(
        organization=organization,
        employee=requester,
        leave_type=leave_type,
        start_date=start_date,
        end_date=end_date,
        requested_days=days,
        reason=reason,
        backdated=start_date < clock.local_today(organization),
        submitted_at=now,
        routed_to=route.target,
        steps=build_steps(organization, route),
    )
    if file_info:
        request.attachment = attachment
        request.attachment_name, request.attachment_size, request.attachment_content_type = (
            file_info
        )
    request.save()
    LeaveParticipant.objects.bulk_create(
        LeaveParticipant(
            request=request, employee_id=employee_id, kind=kind, mandatory=mandatory, position=i
        )
        for i, (employee_id, kind, mandatory) in enumerate(participants_of(route))
    )
    notify_event("submitted", request, requester.user)
    return request


# --- act and cancel -----------------------------------------------------------------------


def _lock(request: LeaveRequest) -> LeaveRequest:
    return LeaveRequest.objects.select_for_update().get(pk=request.pk)


def _settle(request: LeaveRequest, before: str, after: str, actor) -> None:
    """Ledger effect of a status change; never deducts or returns the same request twice."""
    year = policy.leave_year_of(request.start_date)

    def has(kind: str) -> bool:
        return LeaveLedgerEntry.objects.filter(request=request, kind=kind).exists()

    if after == "approved" and before != "approved" and not has(LedgerKind.DEDUCTION):
        add_entry(
            request.employee,
            leave_type=request.leave_type,
            year=year,
            kind=LedgerKind.DEDUCTION,
            days=request.requested_days,
            reason=f"Approved leave {request.start_date.isoformat()} to "
            f"{request.end_date.isoformat()}",
            actor=actor,
            request=request,
        )
    if (
        after == "cancelled"
        and before == "approved"
        and has(LedgerKind.DEDUCTION)
        and not has(LedgerKind.REVERSAL)
    ):
        add_entry(
            request.employee,
            leave_type=request.leave_type,
            year=year,
            kind=LedgerKind.REVERSAL,
            days=request.requested_days,
            reason="Approved leave cancelled before it started",
            actor=actor,
            request=request,
        )


def _record_action(request: LeaveRequest, actor_employee: Employee, kind: str, comment, now):
    steps = steps_of(request)
    ApprovalAction.objects.create(
        request=request,
        step_id=step_id_for(steps, str(actor_employee.pk), kind),
        actor=actor_employee,
        kind=kind,
        comment=comment or "",
        at=now,
    )


def act(viewer, request: LeaveRequest, *, action: str, comment: str | None, version: int):
    locked = _lock(request)
    if locked.version != version:
        raise ConflictError(CONFLICT, "conflict")
    actions = actions_of(locked)
    before = locked.status
    allowed = allowed_for(locked, viewer, actions)
    if action not in allowed:
        decided = evaluate(steps_of(locked), actions).outcome != "pending"
        acted = any(
            a.actor_id == str(viewer.pk)
            and (a.kind in ("approve", "decline") or a.kind.startswith("recommend"))
            for a in actions
        )
        if decided or acted:
            raise ConflictError(ALREADY_DECIDED, "already_decided")
        raise PermissionError("You do not have permission to do this.")
    comment = (comment or "").strip() or None
    if action in REASON_REQUIRED and len(comment or "") < policy.REASON_MIN_LENGTH:
        raise _invalid(
            f"Give a reason (at least {policy.REASON_MIN_LENGTH} characters).", "comment_required"
        )
    steps = steps_of(locked)
    projected = derive_status(
        steps,
        [*actions, Action(str(viewer.pk), action, step_id_for(steps, str(viewer.pk), action))],
    )
    if projected == "approved" and before != "approved":
        lock_employee(locked.employee)
        year = policy.leave_year_of(locked.start_date)
        ensure_allocated(locked.employee, year)
        remaining = balance_of(locked.employee, year, locked.leave_type)["remaining"]
        if remaining < locked.requested_days and not policy.ALLOW_NEGATIVE_BALANCE:
            raise ConflictError(
                f"Only {remaining} {LEAVE_TYPE_LABELS[locked.leave_type]} days remain, so this "
                "request cannot be approved.",
                "insufficient_balance",
            )
    now = clock.now()
    actor_employee = Employee.objects.select_related("user").get(pk=viewer.pk)
    _record_action(locked, actor_employee, action, comment, now)
    locked.status = projected
    locked.version += 1
    if projected in ("approved", "declined") and before not in ("approved", "declined"):
        locked.decided_at = now
    locked.save(update_fields=["status", "version", "decided_at", "updated_at"])
    _settle(locked, before, projected, viewer)
    if projected != before and projected in ("approved", "declined"):
        audit_status(locked, viewer, projected, before, projected, comment)
        notify_event(projected, locked, viewer, comment=comment)
    return locked


def cancel(viewer, request: LeaveRequest, *, reason: str | None, version: int):
    if str(viewer.pk) != str(request.employee_id):
        raise PermissionError("You do not have permission to do this.")
    locked = _lock(request)
    if locked.version != version:
        raise ConflictError(CONFLICT, "conflict")
    if "cancel" not in allowed_for(locked, viewer):
        raise ConflictError("This request can no longer be cancelled.", "cannot_cancel")
    before = locked.status
    reason = (reason or "").strip() or None
    now = clock.now()
    _record_action(locked, locked.employee, "cancel", reason, now)
    locked.status = "cancelled"
    locked.version += 1
    locked.save(update_fields=["status", "version", "updated_at"])
    if before == "approved":
        lock_employee(locked.employee)
    _settle(locked, before, "cancelled", viewer)
    audit_status(locked, viewer, "cancelled", before, "cancelled", reason)
    notify_event("cancelled", locked, viewer, was_pending=before != "approved")
    return locked
