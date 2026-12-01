"""Who is on approved leave on a day: attendance counts them as on leave, not missing."""

from datetime import date


def on_leave_employee_ids(organization, day: date) -> set[str]:
    """Ids of people with approved leave covering `day` (a leave working day)."""
    from django.apps import apps

    if not apps.is_installed("leave"):
        return set()
    from leave.queries import on_leave_ids

    return on_leave_ids(organization, day)
