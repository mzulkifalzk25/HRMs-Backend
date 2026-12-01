from django.db import transaction

from company_settings.domain.services.settings import (
    add_holiday,
    remove_holiday,
    update_allocation,
    update_approvals,
    update_company,
)
from company_settings.models import CompanySettings
from company_settings.queries import get_holiday, get_settings
from shared.tenancy import require_organization


class GetSettingsUseCase:
    def execute(self, actor) -> CompanySettings:
        return get_settings(require_organization(actor))


class UpdateCompanyUseCase:
    @transaction.atomic
    def execute(self, actor, data: dict) -> CompanySettings:
        require_organization(actor)
        return update_company(actor, data)


class UpdateAllocationUseCase:
    @transaction.atomic
    def execute(self, actor, allocation: dict) -> CompanySettings:
        require_organization(actor)
        return update_allocation(actor, allocation)


class UpdateApprovalsUseCase:
    @transaction.atomic
    def execute(self, actor, data: dict) -> CompanySettings:
        require_organization(actor)
        return update_approvals(actor, **data)


class AddHolidayUseCase:
    @transaction.atomic
    def execute(self, actor, data: dict) -> CompanySettings:
        organization = require_organization(actor)
        add_holiday(actor, **data)
        return get_settings(organization)


class RemoveHolidayUseCase:
    @transaction.atomic
    def execute(self, actor, holiday_id) -> CompanySettings:
        organization = require_organization(actor)
        remove_holiday(actor, get_holiday(organization, holiday_id))
        return get_settings(organization)
