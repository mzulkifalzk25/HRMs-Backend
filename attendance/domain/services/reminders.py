"""Attendance reminders (H.2, D-093), run by `manage.py send_attendance_reminders` from cron.

- No check-in by 09:15 on Monday-Friday: active people without a record today and not on
  approved leave; once per person and day.
- Missing check-out: from 09:00 the next day, for records of the last 7 days with a check-in and
  no check-out; once per record. Sessions are never closed automatically (Q-ATT-06).
Weekends and holidays beyond Mon-Fri have no rule yet (Q-ATT-05).
"""

from datetime import time, timedelta

from attendance.models import AttendanceRecord
from attendance.queries import active_people, on_leave_employee_ids
from notifications.domain.rules import ATTENDANCE_LINK
from notifications.domain.services.notify import notify
from notifications.models import NotificationType
from shared import clock

WORKING_WEEKDAYS = {0, 1, 2, 3, 4}  # Monday-Friday
CHECK_IN_REMINDER_AT = time(9, 15)
MISSING_CHECK_OUT_REMINDER_AT = time(9, 0)
LOOKBACK_DAYS = 7


def _display_date(day) -> str:
    return f"{day.day} {day.strftime('%b %Y')}"


def send_reminders(organization) -> int:
    """Creates the reminders that are due now; returns how many were created."""
    now = clock.local_now(organization)
    today = now.date()
    created = 0
    people = list(active_people(organization).select_related("user"))
    if today.weekday() in WORKING_WEEKDAYS and now.time() >= CHECK_IN_REMINDER_AT:
        checked_in = set(
            AttendanceRecord.objects.for_org(organization)
            .filter(date=today)
            .values_list("employee_id", flat=True)
        )
        on_leave = on_leave_employee_ids(organization, today)
        for person in people:
            if person.pk in checked_in or str(person.pk) in on_leave:
                continue
            created += bool(
                notify(
                    person.user,
                    NotificationType.ATTENDANCE_REMINDER,
                    "You have not checked in today",
                    link=ATTENDANCE_LINK,
                    actor_name="System",
                    source_type="attendance_reminder",
                    dedupe_key=f"check-in:{today.isoformat()}",
                )
            )
    open_records = (
        AttendanceRecord.objects.for_org(organization)
        .filter(
            employee__in=people,
            check_in_at__isnull=False,
            check_out_at__isnull=True,
            date__lt=today,
            date__gte=today - timedelta(days=LOOKBACK_DAYS),
        )
        .select_related("employee__user")
    )
    for record in open_records:
        due = record.date + timedelta(days=1)
        if today == due and now.time() < MISSING_CHECK_OUT_REMINDER_AT:
            continue
        created += bool(
            notify(
                record.employee.user,
                NotificationType.ATTENDANCE_REMINDER,
                f"You did not check out on {_display_date(record.date)}",
                link=ATTENDANCE_LINK,
                actor_name="System",
                source_type="attendance",
                source_id=record.pk,
                dedupe_key=f"check-out:{record.pk}",
            )
        )
    return created
