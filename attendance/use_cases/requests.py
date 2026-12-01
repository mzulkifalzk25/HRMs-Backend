from django.db import transaction
from django.db.models import QuerySet

from attendance.domain.services import requests as service
from attendance.models import AttendanceCorrectionRequest
from attendance.queries import get_visible_request, org_requests
from attendance.use_cases.records import own_employee
from shared.tenancy import require_organization


class ListRequestsUseCase:
    """`mine`: own requests; `to_review`: requests the caller may decide (HR: all but own)."""

    def execute(self, actor, *, scope: str, status: str | None):
        requests: QuerySet[AttendanceCorrectionRequest] = org_requests(require_organization(actor))
        if scope == "mine":
            requests = requests.filter(employee_id=actor.pk)
        else:
            requests = requests.exclude(employee_id=actor.pk)
            if actor.role != "hr_admin":
                requests = requests.filter(deciders=actor.pk)
        if status:
            requests = requests.filter(status=status)
        return requests.order_by("-submitted_at", "pk")


class SubmitRequestUseCase:
    @transaction.atomic
    def execute(self, actor, data: dict) -> AttendanceCorrectionRequest:
        request = service.submit(own_employee(actor), **data)
        return get_visible_request(actor, request.pk)


class DecideRequestUseCase:
    @transaction.atomic
    def execute(self, actor, request_id, *, approve: bool, note: str | None):
        request = get_visible_request(actor, request_id)
        service.decide(actor, request, approve=approve, note=note)
        return get_visible_request(actor, request_id)


class CancelRequestUseCase:
    @transaction.atomic
    def execute(self, actor, request_id):
        request = get_visible_request(actor, request_id)
        service.cancel(actor, request)
        return get_visible_request(actor, request_id)
