"""Leave request reads. Visibility: the requester, participants, the viewer's scope, HR."""

from datetime import date

from django.db.models import Prefetch, Q, QuerySet

from company_settings.queries import holiday_dates
from employees.domain.services.scope import visible_employee_ids
from leave.domain.duration import is_leave_working_day
from leave.models import ApprovalAction, LeaveParticipant, LeaveRequest, LeaveStatus
from shared.exceptions import NotFoundError


def org_requests(organization) -> QuerySet[LeaveRequest]:
    return (
        LeaveRequest.objects.for_org(organization)
        .select_related("employee__user", "employee__user__department")
        .prefetch_related(
            Prefetch(
                "participants",
                queryset=LeaveParticipant.objects.select_related("employee__user"),
            ),
            Prefetch("actions", queryset=ApprovalAction.objects.select_related("actor__user")),
        )
    )


def visible_requests(viewer) -> QuerySet[LeaveRequest]:
    requests = org_requests(viewer.organization)
    if viewer.role == "hr_admin":
        return requests
    ids = visible_employee_ids(viewer) if viewer.role != "employee" else set()
    return requests.filter(
        Q(employee_id=viewer.pk)
        | Q(employee_id__in=ids or [])
        | Q(participants__employee=viewer.pk)
    ).distinct()


def get_visible_request(viewer, request_id) -> LeaveRequest:
    found = visible_requests(viewer).filter(pk=request_id).first()
    if found is None:
        raise NotFoundError("The requested leave request was not found.", "leave_not_found")
    return found


def on_leave_ids(organization, day: date) -> set[str]:
    """People with approved leave covering `day`, when `day` is a leave working day."""
    if not is_leave_working_day(day, holiday_dates(organization, day, day)):
        return set()
    rows = LeaveRequest.objects.for_org(organization).filter(
        status=LeaveStatus.APPROVED, start_date__lte=day, end_date__gte=day
    )
    return {str(i) for i in rows.values_list("employee_id", flat=True)}
