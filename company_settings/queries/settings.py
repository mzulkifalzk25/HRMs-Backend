"""Settings reads. `get_settings` creates the organization's row on first use."""

from datetime import date

from django.db.models import QuerySet

from company_settings.models import CompanySettings, Holiday
from shared.exceptions import NotFoundError


def get_settings(organization) -> CompanySettings:
    found, _ = CompanySettings.objects.select_related("updated_by").get_or_create(
        organization=organization,
        defaults={
            "company_name": organization.name[:120],
            "contact_email": organization.contact_email,
        },
    )
    return found


def org_holidays(organization) -> QuerySet[Holiday]:
    return Holiday.objects.for_org(organization)


def holiday_dates(organization, start: date | None = None, end: date | None = None) -> set[date]:
    """Holiday dates, optionally limited to an inclusive range (leave duration, reports)."""
    holidays = org_holidays(organization)
    if start is not None:
        holidays = holidays.filter(date__gte=start)
    if end is not None:
        holidays = holidays.filter(date__lte=end)
    return set(holidays.values_list("date", flat=True))


def get_holiday(organization, holiday_id) -> Holiday:
    holiday = org_holidays(organization).filter(pk=holiday_id).first()
    if holiday is None:
        raise NotFoundError("The requested holiday was not found.", "holiday_not_found")
    return holiday
