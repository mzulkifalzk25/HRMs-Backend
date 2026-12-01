"""Settings changes. Each change is audited with its section label and the changed values."""

from audit.domain.services.entries import record
from audit.models import AuditAction, AuditEntity
from company_settings.domain.rules import (
    COMPANY_LABELS,
    HOLIDAY_TAKEN,
    LEAVE_TYPE_LABELS,
    LEAVE_TYPES,
)
from company_settings.models import CompanySettings, DecisionRule, Holiday
from company_settings.queries import get_settings
from shared.exceptions import DomainError


def _diff(before: dict[str, str], after: dict[str, str]) -> tuple[dict, dict]:
    keys = [k for k in after if before.get(k) != after[k]]
    return {k: before.get(k, "") for k in keys}, {k: after[k] for k in keys}


def _touch(settings: CompanySettings, actor, section: str, before: dict, after: dict) -> None:
    settings.updated_by = actor
    settings.save()
    record(
        actor,
        AuditAction.UPDATED,
        AuditEntity.SETTINGS,
        settings.pk,
        section,
        before=before or None,
        after=after or None,
    )


def update_company(actor, data: dict) -> CompanySettings:
    settings = get_settings(actor.organization)

    def label(values: dict) -> dict[str, str]:
        return {COMPANY_LABELS[k]: str(values[k]) for k in COMPANY_LABELS}

    current = {k: getattr(settings, k) for k in COMPANY_LABELS}
    new = {k: (data.get(k) or "").strip() for k in COMPANY_LABELS}
    before, after = _diff(label(current), label(new))
    if after:
        for field, value in new.items():
            setattr(settings, field, value)
        _touch(settings, actor, "Company information", before, after)
    return settings


def update_allocation(actor, allocation: dict[str, int]) -> CompanySettings:
    """Applies to first allocations of a year only; existing balances stay (contract K3)."""
    settings = get_settings(actor.organization)

    def label(allocation_: dict) -> dict[str, str]:
        return {LEAVE_TYPE_LABELS[t]: str(allocation_.get(t, 0)) for t in LEAVE_TYPES}

    before, after = _diff(label(settings.default_allocation), label(allocation))
    if after:
        settings.default_allocation = {t: allocation[t] for t in LEAVE_TYPES}
        _touch(settings, actor, "Leave allocation", before, after)
    return settings


def update_approvals(actor, *, decision_rule: str, review_required: bool) -> CompanySettings:
    """New requests only; requests already submitted keep their workflow (contract K4)."""
    settings = get_settings(actor.organization)

    def label(rule: str, required: bool) -> dict[str, str]:
        return {
            "Several managers": DecisionRule(rule).label,
            "Review required": "Yes" if required else "No",
        }

    before, after = _diff(
        label(settings.decision_rule, settings.review_required),
        label(decision_rule, review_required),
    )
    if after:
        settings.decision_rule = decision_rule
        settings.review_required = review_required
        _touch(settings, actor, "Approval workflow", before, after)
    return settings


def add_holiday(actor, *, date, name: str) -> Holiday:
    organization = actor.organization
    if Holiday.objects.for_org(organization).filter(date=date).exists():
        raise DomainError(HOLIDAY_TAKEN, "holiday_date_taken")
    holiday = Holiday.objects.create(organization=organization, date=date, name=name.strip())
    _touch(get_settings(organization), actor, "Holidays", {}, {date.isoformat(): holiday.name})
    return holiday


def remove_holiday(actor, holiday: Holiday) -> None:
    before = {holiday.date.isoformat(): holiday.name}
    holiday.delete()
    _touch(get_settings(actor.organization), actor, "Holidays", before, {})
