from django.db.models import QuerySet

from attendance.models import AttendanceCorrectionRequest
from shared.exceptions import NotFoundError


def org_requests(organization) -> QuerySet[AttendanceCorrectionRequest]:
    return (
        AttendanceCorrectionRequest.objects.for_org(organization)
        .select_related("employee__user", "decided_by__user")
        .prefetch_related("deciders__user")
    )


def get_visible_request(viewer, request_id) -> AttendanceCorrectionRequest:
    """Visible to the requester, HR and the deciders; anyone else gets 404."""
    found = org_requests(viewer.organization).filter(pk=request_id).first()
    visible = found is not None and (
        str(found.employee_id) == str(viewer.pk)
        or viewer.role == "hr_admin"
        or any(str(d.pk) == str(viewer.pk) for d in found.deciders.all())
    )
    if not visible:
        raise NotFoundError("The requested correction request was not found.", "request_not_found")
    return found
