"""The one source of "now" and of calendar dates in the organization's time zone (D-050).

Policy decisions (attendance date, Late-In, leave days, report ranges) use the organization's
zone (default Asia/Karachi), never the server's. Call `clock.now()` (module attribute) so tests can
freeze time with `monkeypatch.setattr(clock, "now", ...)`.
"""

from datetime import date, datetime, time, timedelta

from django.utils import timezone


def now() -> datetime:
    return timezone.now()


def local_now(organization) -> datetime:
    return now().astimezone(organization.zone)


def local_today(organization) -> date:
    return local_now(organization).date()


def local_date(instant: datetime, organization) -> date:
    return instant.astimezone(organization.zone).date()


def day_start(day: date, organization) -> datetime:
    """The first instant of a calendar day in the organization's zone."""
    return datetime.combine(day, time.min, tzinfo=organization.zone)


def day_range(start: date, end: date, organization) -> tuple[datetime, datetime]:
    """[start 00:00, day after end 00:00) for inclusive date filters on instants."""
    return day_start(start, organization), day_start(end + timedelta(days=1), organization)
