from django.db import transaction

from departments.domain.services.departments import delete_department
from departments.models import Department


class DeleteDepartmentUseCase:
    @transaction.atomic
    def execute(self, department: Department) -> None:
        delete_department(department)
