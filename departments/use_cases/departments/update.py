from django.db import transaction

from departments.domain.services.departments import update_department
from departments.models import Department
from departments.queries import get_department


class UpdateDepartmentUseCase:
    @transaction.atomic
    def execute(self, department: Department, changes: dict) -> Department:
        update_department(department, changes)
        return get_department(department.organization, department.pk)
