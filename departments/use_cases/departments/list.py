from django.db.models import QuerySet

from departments.models import Department
from departments.queries import org_departments
from shared.tenancy import require_organization


class ListDepartmentsUseCase:
    def execute(self, actor) -> QuerySet[Department]:
        return org_departments(require_organization(actor))
