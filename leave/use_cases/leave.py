from django.db import transaction
from django.db.models import QuerySet

from employees.models import Employee
from employees.queries import get_employee
from leave.domain.services import requests as service
from leave.domain.services.ledger import adjust_allocation, ensure_allocated
from leave.domain.workflow import OPEN_STATUSES, Step, stage_for
from leave.models import LeaveRequest, LeaveStatus, ParticipantKind
from leave.queries import compute_balances, get_visible_request, ledger_entries, visible_requests
from shared import clock
from shared.exceptions import NotFoundError
from shared.tenancy import require_organization


def _own(actor) -> Employee:
    return get_employee(require_organization(actor), actor.pk)


def _subject(actor, employee_id) -> Employee:
    """Own record, or anyone's for HR (G1/G2: others' balances are HR only)."""
    organization = require_organization(actor)
    if employee_id is None or str(employee_id) == str(actor.pk):
        return get_employee(organization, actor.pk)
    if actor.role != "hr_admin":
        raise PermissionError("You do not have permission to do this.")
    return get_employee(organization, employee_id)


def _year(actor, year) -> int:
    return year or clock.local_today(actor.organization).year


class BalancesUseCase:
    @transaction.atomic
    def execute(self, actor, *, employee_id=None, year=None) -> list[dict]:
        employee, year = _subject(actor, employee_id), _year(actor, year)
        ensure_allocated(employee, year)
        return compute_balances(employee, year)


class LedgerUseCase:
    @transaction.atomic
    def execute(self, actor, *, employee_id=None, year=None):
        employee, year = _subject(actor, employee_id), _year(actor, year)
        ensure_allocated(employee, year)
        return ledger_entries(employee, year).order_by("at", "created_at")


class AdjustAllocationUseCase:
    @transaction.atomic
    def execute(self, actor, data: dict):
        organization = require_organization(actor)
        employee = get_employee(organization, data.pop("employee_id"))
        user = employee.user
        if not user.is_active or user.deactivated_at is not None:
            raise NotFoundError("The requested employee was not found.", "employee_not_found")
        return adjust_allocation(actor, employee, **data)


class RoutePreviewUseCase:
    def execute(self, actor, manager_ids):
        return service.route_for(_own(actor), manager_ids or None)


class MyRequestsUseCase:
    def execute(self, actor) -> QuerySet[LeaveRequest]:
        return visible_requests(actor).filter(employee_id=actor.pk).order_by("-submitted_at", "pk")


class SubmitRequestUseCase:
    @transaction.atomic
    def execute(self, actor, data: dict) -> LeaveRequest:
        request = service.submit(_own(actor), **data)
        return get_visible_request(actor, request.pk)


class ListRequestsUseCase:
    def execute(self, actor) -> QuerySet[LeaveRequest]:
        require_organization(actor)
        if actor.role == "employee":
            raise PermissionError("You do not have permission to do this.")
        return visible_requests(actor)


class GetRequestUseCase:
    def execute(self, actor, request_id) -> LeaveRequest:
        require_organization(actor)
        return get_visible_request(actor, request_id)


class ActUseCase:
    @transaction.atomic
    def execute(self, actor, request_id, *, action, comment, version) -> LeaveRequest:
        request = get_visible_request(actor, request_id)
        service.act(actor, request, action=action, comment=comment, version=version)
        return get_visible_request(actor, request_id)


class CancelUseCase:
    @transaction.atomic
    def execute(self, actor, request_id, *, reason, version) -> LeaveRequest:
        request = get_visible_request(actor, request_id)
        service.cancel(actor, request, reason=reason, version=version)
        return get_visible_request(actor, request_id)


class InboxUseCase:
    """`pending`: requests waiting for the caller's decision or recommendation, oldest first;
    `history`: requests the caller acted on (except cancel), latest action first."""

    def execute(self, actor, tab: str) -> list[tuple[LeaveRequest, str]]:
        viewer_id = str(actor.pk)
        requests = visible_requests(actor).exclude(employee_id=actor.pk)
        if tab == "pending":
            candidates = requests.filter(
                status__in=OPEN_STATUSES,
                participants__employee=actor.pk,
                participants__kind__in=[ParticipantKind.DECISION_MAKER, ParticipantKind.REVIEWER],
            ).order_by("submitted_at", "pk")
            items = []
            for request in candidates:
                allowed = service.allowed_for(request, actor)
                if "approve" in allowed or "recommend_approve" in allowed:
                    items.append((request, stage_for(allowed)))
            return items
        acted = requests.filter(actions__actor=actor.pk).exclude(actions__kind="cancel")
        items = []
        for request in acted.distinct():
            mine = [a for a in request.actions.all() if str(a.actor_id) == viewer_id]
            if not mine:
                continue
            steps = [Step.from_dict(s) for s in request.steps]
            decider = any(s.kind == "decision" and viewer_id in s.assignee_ids for s in steps)
            reviewer = any(s.kind == "review" and viewer_id in s.assignee_ids for s in steps)
            stage = "final_approval" if decider else "recommendation" if reviewer else "review"
            items.append((request, stage, max(a.at for a in mine)))
        items.sort(key=lambda item: item[2], reverse=True)
        return [(request, stage) for request, stage, _ in items]


class SummaryUseCase:
    """G12: pending, approved starting this month, distinct people on leave today (scoped)."""

    def execute(self, actor) -> dict:
        from leave.queries import on_leave_ids

        organization = require_organization(actor)
        today = clock.local_today(organization)
        requests = visible_requests(actor)
        if actor.role != "employee":
            requests = requests.exclude(employee_id=actor.pk)
        approved = requests.filter(status=LeaveStatus.APPROVED)
        visible_people = {str(i) for i in requests.values_list("employee_id", flat=True)}
        return {
            "pending": requests.filter(status__in=OPEN_STATUSES).count(),
            "approved_this_month": approved.filter(
                start_date__year=today.year, start_date__month=today.month
            ).count(),
            "on_leave_today": len(on_leave_ids(organization, today) & visible_people),
        }
