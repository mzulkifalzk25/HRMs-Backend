from django.db import transaction
from django.db.models import QuerySet

from employees.domain.services.designations import create_designation, update_designation
from employees.models import Designation
from employees.queries import get_designation, org_designations
from shared.tenancy import require_organization


class ListDesignationsUseCase:
    def execute(self, actor) -> QuerySet[Designation]:
        return org_designations(require_organization(actor))


class CreateDesignationUseCase:
    @transaction.atomic
    def execute(self, actor, *, title: str) -> Designation:
        organization = require_organization(actor)
        designation = create_designation(organization, title=title)
        return get_designation(organization, designation.pk)


class UpdateDesignationUseCase:
    @transaction.atomic
    def execute(self, designation: Designation, changes: dict) -> Designation:
        update_designation(designation, changes)
        return get_designation(designation.organization, designation.pk)
