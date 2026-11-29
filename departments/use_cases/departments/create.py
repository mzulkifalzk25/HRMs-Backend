from django.db import transaction

from departments.domain.services.departments import create_department
from departments.models import Department
from departments.queries import get_department
from shared.tenancy import require_organization


class CreateDepartmentUseCase:
    @transaction.atomic
    def execute(self, actor, *, name: str, code: str | None = None) -> Department:
        organization = require_organization(actor)
        department = create_department(organization, name=name, code=code)
        return get_department(organization, department.pk)  # with headcount
