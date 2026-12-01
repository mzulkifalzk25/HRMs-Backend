"""Today's attendance in the viewer's scope (F9)."""

from attendance.models import AttendanceRecord, CheckInStatus
from attendance.queries import active_people, on_leave_employee_ids
from employees.domain.services.scope import visible_employee_ids
from shared import clock


def scope_ids(viewer) -> set[str] | None:
    """None = everyone (HR); an Employee sees only themselves."""
    if viewer.role == "employee":
        return {str(viewer.pk)}
    return visible_employee_ids(viewer)


def today_summary(viewer) -> dict:
    organization = viewer.organization
    today = clock.local_today(organization)
    people = active_people(organization)
    ids = scope_ids(viewer)
    if ids is not None:
        people = people.filter(pk__in=ids)
    people_ids = {str(i) for i in people.values_list("pk", flat=True)}
    records = AttendanceRecord.objects.for_org(organization).filter(employee_id__in=people_ids)
    todays = list(records.filter(date=today).values_list("employee_id", "check_in_status"))
    checked_in = {str(e) for e, _ in todays}
    on_leave = (on_leave_employee_ids(organization, today) & people_ids) - checked_in
    incomplete = records.filter(
        check_in_at__isnull=False, check_out_at__isnull=True, date__lt=today
    ).count()
    return {
        "date": today,
        "total": len(people_ids),
        "present": len(todays),
        "late": sum(1 for _, status in todays if status == CheckInStatus.LATE),
        "on_leave": len(on_leave),
        "not_checked_in": len(people_ids) - len(todays) - len(on_leave),
        "absent": 0,  # the definition of absent is open (Q-ATT-02)
        "incomplete": incomplete,
    }
